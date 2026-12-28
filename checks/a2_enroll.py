"""Owner-controlled enrollment and signed receipts for an independent guard."""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import trial
from checks import a2, a2_funding, compact, preflight
from checks.a2_evidence import OWNER_STOP, validate_id
from checks.a2_guard import protected, require

VOLUME = "autoforge-a2_state"
ETC, BASE = a2.ETC, a2.BASE


def trusted(path):
    info=path.lstat()
    require(not path.is_symlink() and info.st_uid==0 and not info.st_mode & 0o022,
            "Require root ownership and no other writers for "+path.name)


def source(revision):
    for path in (ETC,BASE,a2.ROOT,a2.ROOT.parent):
        trusted(path)
    trusted(ETC/"funding.json")
    require(os.geteuid()==0 and a2.ROOT==Path("/opt/autoforge"),"Use the staged root-owned repository")
    require(a2.run("git","rev-parse","HEAD")==revision and a2.run("git","branch","--show-current")=="main"
            and not a2.run("git","status","--porcelain","--ignored"),"Unapproved or dirty main")
    require(not a2.run("find",".","(","!","-user","root","-o","-perm","/022","-o","-type","l",")","-print","-quit"),
            "Untrusted files in release")
    require(a2.run("timedatectl","show","-p","NTPSynchronized","--value")=="yes","NTP unavailable")
    return a2.resources(BASE)


def volume():
    item,=json.loads(a2.run("docker","volume","inspect",VOLUME))
    require(item["Driver"]=="local" and not item["Options"] and item["Name"]==VOLUME
            and item["Labels"]["com.docker.compose.project"]=="autoforge-a2","Wrong database volume")
    return (item["CreatedAt"],os.stat(item["Mountpoint"]).st_ino)


def images(deep=False):
    services=json.loads(a2.run(*a2.COMPOSE,"config","--format","json"))["services"]
    base=json.loads(a2.run(*a2.COMPOSE[:-2],"config","--format","json"))["services"]
    compact.validate(base)
    ids={}
    for name,service in services.items():
        require(service["restart"]=="no" and service["image"]==base[name]["image"],"Unsafe overlay")
        item,=json.loads(a2.run("docker","image","inspect",service["image"]))
        require(item["Architecture"]=="arm64" and item["Os"]=="linux","Require native images")
        ids[name]=item["Id"]
    receipts=BASE/"qualification"
    require((receipts/"revision").read_text().strip()==a2.run("git","rev-parse","HEAD")
            and (receipts/"passed").read_text().splitlines()==[ids[k] for k in ("api","worker","edge")],
            "Qualify the exact images on this host")
    if deep:
        checked=preflight.check_images(preflight.inventory(a2.ROOT))
        require(all(ids[k]==v for k,v in checked.items()),"Source drift")
    return ids


def secrets():
    result={}
    for name in ("chain.pem","key.pem","staff-ca.pem","backup.key","mfa.key","guard.pub"):
        path=ETC/name
        trusted(path)
        info=path.stat()
        require(path.is_file() and not info.st_mode & 0o007 and info.st_size>0,"Unsafe secret "+name)
        result[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    cert=a2.run("openssl","x509","-in",ETC/"chain.pem","-checkend","86400","-noout","-pubkey")
    require(a2.run("openssl","pkey","-in",ETC/"key.pem","-pubout") in cert,"Certificate and key differ")
    a2.run("openssl","x509","-in",ETC/"staff-ca.pem","-checkend","86400","-noout")
    return result


def no_writers(allow_stack=False):
    writers=set()
    for cid in a2.run("docker","ps","--filter","volume="+VOLUME,"--quiet").splitlines():
        row,=json.loads(a2.run("docker","inspect",cid))
        labels=row["Config"]["Labels"]
        role=labels.get("com.docker.compose.service")
        require(role not in writers,"Duplicate database writer")
        writers.add(role)
        require(allow_stack and labels.get("com.docker.compose.project")=="autoforge-a2"
                and labels.get("com.docker.compose.service") in ("api","worker")
                and labels.get("com.docker.compose.oneoff","").lower()=="false","Another writer exists")


def preflight_host(revision):
    checks={"source/ARM64/clock":lambda:source(revision),"native image inventory":lambda:images(True),
            "TLS and keys":secrets,"original volume":volume,"exclusive writer":no_writers,
            "recovery":lambda:recovery(approval(revision)),
            "funding":lambda:funding(int(time.time())),
            "approval":lambda:approval(revision),"latch":lambda:require(not a2.requested(),"Permanent stop")}
    errors=[]
    for name,check in checks.items():
        try:
            check()
            print("PASS",name)
        except Exception as exc:
            errors.append(name)
            print("HOLD",name,str(exc) if isinstance(exc,(ValueError,PermissionError,FileNotFoundError)) else type(exc).__name__)
    require(not errors,"Resolve outstanding gates before enrollment")


def host_id():
    # Link-local IMDSv2 only. No proxy, redirects or metadata logging.
    conn=http.client.HTTPConnection("169.254.169.254",timeout=3)
    try:
        conn.request("GET","/opc/v2/instance/id",headers={"Authorization":"Bearer Oracle"})
        response=conn.getresponse()
        require(response.status==200,"Cannot verify machine identity")
        target=response.read(512).decode("ascii").strip()
        validate_id(target)
        return target
    finally:
        conn.close()


def accept_mode(a):
    mode = a.get("guardian", "linux")
    require(mode in ("linux","serverless"), "Unknown guardian")
    if mode == "serverless":
        require(a["trial_approval"] == "ACCEPT NO GUARANTEED EARLY OCI STOP" and
                all(a[k] is True for k in ("unupgraded","terms_verified","cloudflare_free",
                                           "drive_free","all_compartments","no_other_automation")),
                "Missing trial-only consent")
    else:
        require(a["stop_drill"] is True, "Missing stop drill")


def cloud():
    return os.path.lexists(ETC/"signed.json")


def recovery(owner):
    if owner.get("guardian")=="serverless":
        from checks.serverless import pins
        pins()
        drive("check")
    else:
        require(a2.REMOTE.is_mount() and (a2.REMOTE/"guard").is_dir()
                and a2.REMOTE.stat().st_dev!=BASE.stat().st_dev,"Missing recovery mount")


def drive(*args):
    return a2.run(BASE/"qualification/venv/bin/python","-B","-m","checks.drive",*args,timeout=115)


def power_for(h):
    if h.get("guardian")=="serverless":
        from checks.serverless import Guardian
        return Guardian(h["identity"])
    return Remote(h["identity"])


def approval(revision):
    a=protected(ETC/"approval.json")
    accept_mode(a)
    require(cloud()==(a.get("guardian")=="serverless"), "Check signed evidence and guardian mode")
    validate_id(a["target"])
    require(a["target"]==host_id(),"Wrong OCI machine")
    require(a["revision"]==revision and a["schedule"] and a["approval"]=="ENROLL PRIVATE A2"
            and all(a[k] is True for k in ("fingerprint","reboot","native_drill","tls_trusted",
                       "independent_restore","exclusive_writer","no_extra_cost")),
            "Missing owner acceptance")
    return a


def funding(now):
    if cloud():
        from checks.serverless import load
        bundle=load(identity(protected(ETC/"approval.json")),now)
        return validate_funding(bundle["funding"],bundle["rates"],now)
    return validate_funding(protected(ETC/"funding.json"),protected(ETC/"rates.json"),now)


def validate_funding(c,rates,now):
    data=a2_funding.reconcile(c,rates,now)
    require(trial.instant(c["stop_by"])==OWNER_STOP,"Keep the approved January 1 stop")
    # Check room for a 15-minute provider transition independently of the
    # owner's execution cap. The running policy always uses the earlier cap.
    margin=trial.evaluate(dict(c,stop_by=c["expires"]),now)
    require(margin["ceiling"]>=OWNER_STOP+900,"Independent STOP outside verified funding window")
    return c,data


class Remote:
    external_only = True

    def __init__(self, identity):
        self.identity=identity
        self.channel=a2.REMOTE/"guard"

    def request(self, mode, deadline):
        require(a2.REMOTE.is_mount(),"Guard mount unavailable")
        a2.save(self.channel/"request.json",dict(self.identity,mode=mode,at=int(time.time()),deadline=deadline),0o644)

    def armed(self, deadline):
        self.request("running",deadline)
        receipt=trial.load(self.channel/"permit.json")
        message=receipt["message"]
        with tempfile.TemporaryDirectory() as tmp:
            data,sig=Path(tmp)/"message",Path(tmp)/"signature"
            data.write_text(json.dumps(message,allow_nan=False))
            sig.write_bytes(base64.b64decode(receipt["signature"],validate=True))
            a2.run("openssl","pkeyutl","-verify","-rawin","-pubin","-inkey",ETC/"guard.pub",
                   "-in",data,"-sigfile",sig)
        return (all(message[k]==v for k,v in self.identity.items()) and message["stop"]==OWNER_STOP
                and 0<=time.time()-message["issued"]<120 and deadline<=message["deadline"]<=OWNER_STOP)

    def stop(self):
        self.request("stop",int(time.time()))



def identity(a):
    return {k:a[k] for k in ("target","revision","schedule")}


def verify_runtime(h):
    source(h["revision"])
    owner=approval(h["revision"])
    require(owner.get("guardian","linux")==h.get("guardian","linux"),"Guardian changed")
    if cloud():
        from checks.serverless import pins
        require(h["pins"]==pins(),"Guardian credentials changed")
    require(h["identity"]==identity(owner) and h["volume"]==list(volume())
            and h["images"]==images() and h["secrets"]==secrets(),"Enrolled host identity drift")
    no_writers(True)
    c,_=funding(int(time.time()))
    a2_funding.continuity(c,h)
    return c


def enroll(revision):
    path=BASE/"history.json"
    require(not a2.requested(),"Stop latch present")
    if path.exists():
        h=protected(path)
        require(h["revision"]==revision and h["writer"]==a2.IDENTITY.read_text().strip(),"Different writer")
        a2.decide(verify_runtime(h),h,int(time.time()),power_for(h))
        print("Existing enrollment verified. No history changed.")
        return
    preflight_host(revision)
    owner=approval(revision)
    c,data=funding(int(time.time()))
    image_ids=images(True)
    credentials=secrets()
    original=list(volume())
    init=protected(BASE/"initializing.json")
    require(init["revision"]==revision and init["machine"]==a2.IDENTITY.read_text().strip()
            and init["volume"]==original,"Require original initialized volume")
    sql="""import sqlite3
db=sqlite3.connect('file:/data/state.db?mode=ro',uri=True)
assert db.execute("pragma integrity_check").fetchall()==[("ok",)]
assert db.execute("select 1 from accounts where role='owner' and enabled=1 and otp is not null and verifier is not null").fetchone()
assert db.execute("select value from controls where name='paused'").fetchone()==('1',)
"""
    a2.run(*a2.COMPOSE,"run","--rm","--no-deps","-T","worker","python","-c",sql)
    stamp=a2.backup()
    now=int(time.time())
    require(c==funding(now)[0] and now<data["deadline"]-1800 and not a2.requested(),"Recheck authorization")
    binding=identity(owner)
    extra={}
    if cloud():
        from checks import serverless
        power=serverless.Guardian(binding)
        power.bundle=serverless.load(binding,now)
        require(power.bundle["funding"]==c and power.armed(data["deadline"]),"No valid permit")
        extra=dict(guardian="serverless",pins=serverless.pins(),
                   snapshot=serverless.digest(power.bundle))
    else:
        power=Remote(binding)
        power.request("running",data["deadline"])
        for _ in range(20):
            if (power.channel/"permit.json").exists() and power.armed(data["deadline"]):
                break
            time.sleep(5)
        else:
            raise PermissionError("No fresh signed external permit")
    now=int(time.time())
    require(c==funding(now)[0] and now<data["deadline"]-1800 and not a2.requested(),"Enrollment expired")
    require(original==list(volume()),"Volume replaced")
    no_writers()
    h=dict(revision=revision,identity=binding,volume=original,images=image_ids,secrets=credentials,
           writer=a2.IDENTITY.read_text().strip(),attempts=[],backup=stamp,copied=now,last=now,
           **{k:c[k] for k in ("activated","expires","operation","unposted")},
           **{k:data[k] for k in ("balance","currency","hourly","verified","deadline","ceiling")})
    h.update(extra)
    h["guard_deadline"]=data["deadline"]
    a2.save(path,h)
    print("Enrolled paused. Timer remains under owner control.")


def initialize(revision):
    """One-time, private volume creation and interactive MFA enrollment."""
    require(not a2.requested() and not (BASE/"history.json").exists(),"Existing enrollment or stop")
    source(revision)
    approval(revision)
    funding(int(time.time()))
    images(True)
    secrets()
    recovery(approval(revision))
    no_writers()
    marker=BASE/"initializing.json"
    if marker.exists():
        m=protected(marker)
        require(m["revision"]==revision and m["machine"]==a2.IDENTITY.read_text().strip(),"Resume original initialization")
    else:
        require(not a2.run("docker","volume","ls","--format","{{.Name}}","--filter","name=^"+VOLUME+"$"),
                "Existing volume requires recovery review")
        m=dict(revision=revision,machine=a2.IDENTITY.read_text().strip())
        a2.save(marker,m)
    if "volume" not in m:
        require(not a2.run("docker","volume","ls","--format","{{.Name}}","--filter","name=^"+VOLUME+"$"),
                "Unbound volume after interruption. Preserve it for manual identity review")
        a2.run(*a2.COMPOSE,"run","--rm","--no-deps","-T","worker","python","-c",
               "from integration import application;import owner;owner.emergency(application('/data/state.db').db)")
        m.update(volume=list(volume()))
        a2.save(marker,m)
    require(list(volume())==m["volume"],"Initialized volume changed")
    if not (BASE/"growth/register.sqlite").exists():
        a2.growth("-m","growth.operator","init")
    subprocess.run([*a2.COMPOSE,"run","--rm","--no-deps","api","python","owner.py","setup"],
                   check=True,cwd=a2.ROOT)
