"""Root-owned A2 supervisor. Cloud commands run only on the independent guard."""
from collections import Counter
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

from checks.a1 import SAFE, ROOT
import trial

ETC = Path("/etc/autoforge-a2")
BASE = Path("/var/lib/autoforge-a2")
REMOTE = Path("/mnt/autoforge-recovery")
COMPOSE = ["docker","compose","--env-file","/dev/null","-p","autoforge-a2","-f","compose.private.yaml",
           "-f","deploy/compact.yaml","-f","deploy/a2.yaml"]
IDENTITY = Path("/etc/machine-id")


def run(*args, timeout=20):
    return subprocess.run(args, cwd=ROOT, check=True, timeout=timeout, text=True,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout.strip()


def save(path, obj, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent,mode="w",delete=False) as out:
        json.dump(obj,out,allow_nan=False)
        os.fchmod(out.fileno(),mode)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name,path)
    fd = os.open(path.parent,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def rules(text):
    result = Counter()
    table = ""
    for line in text.splitlines():
        if line.startswith("*"):
            table = line
        if line.startswith("-A "):
            result[table+" "+line] += 1
    return result


def firewall():
    for version, command in (("4","iptables-save"),("6","ip6tables-save")):
        saved = rules(Path("/etc/iptables/rules.v"+version).read_text())
        live = rules(run(command))
        print(version, json.dumps(dict(extra=list((live-saved).elements()),
             missing=list((saved-live).elements()),duplicates=[k for k,v in live.items() if v>1]),
             indent=2))


def resources(folder):
    if platform.machine() != "aarch64" or run("docker","info","--format","{{.Architecture}}") not in ("aarch64","arm64"):
        raise PermissionError("Native ARM64 required")
    cpus = len(os.sched_getaffinity(0))
    docker_cpus = int(run("docker","info","--format","{{.NCPU}}"))
    mem = {row.split(":")[0]:int(row.split()[1]) for row in Path("/proc/meminfo").read_text().splitlines()}
    disk = shutil.disk_usage(folder)
    def sample():
        parts = list(map(int,Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
        return sum(parts), parts[3]+parts[4]
    total, idle = sample()
    time.sleep(.25)
    end, rest = sample()
    if (min(cpus,docker_cpus)<1 or mem["MemTotal"]<6*1024**2 or mem["MemAvailable"]<1024**2
            or disk.free < 4*1024**3 or disk.free < disk.total/10):
        raise PermissionError("Insufficient host headroom")
    return dict(cpus=cpus,docker_cpus=docker_cpus,cpu=round(100*(1-(rest-idle)/(end-total)),1),
                disk=round(100*disk.used/disk.total,1),memory=round(100*(1-mem["MemAvailable"]/mem["MemTotal"]),1))


class Blocked:
    """No owner or environment flag substitutes for independent OCI verification."""
    def armed(self, deadline):
        return False

    def read(self):
        raise PermissionError("Verify OCI manually")


def stop_instance(power, wait=time.sleep):
    # An external observer alone can positively confirm loss of VM power.
    if getattr(power,"external_only",False) is True:
        power.stop()
        return False
    requested = False
    for _ in range(3):
        try:
            state = power.read()
            if state == "STOPPED":
                return True
            if state == "RUNNING" and not requested:
                power.stop()
                requested = True
        except PermissionError:
            break
        except (OSError, TimeoutError):
            pass
        wait(2)
    return False


def database(sql):
    code = ("import sqlite3; db=sqlite3.connect('file:/data/state.db?mode=rw',uri=True,timeout=3);"
            "print(db.execute("+repr(sql)+").fetchone()[0])")
    return run(*COMPOSE,"exec","-T","worker","python","-c",code,timeout=8)


def drain(clock=time.monotonic, sleep=time.sleep):
    end = clock()+60
    while clock()<end:
        if database("SELECT count(*) FROM jobs WHERE status='running'") == "0":
            return
        sleep(2)
    raise TimeoutError("Unfinished jobs retained for lease recovery")


def growth(*cmd, backup=False):
    extra = ["-v",f"{BASE}/backups:/backup","-v",f"{ETC}/backup.key:/key:ro",
             "-v",f"{ROOT}/checks/register_copy.py:/run/copy.py:ro"] if backup else []
    return run(*SAFE,"--cpus=.10","--memory=384m","--memory-swap=384m",
               "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=32m","-v",f"{BASE}/growth:/register",
               "-v",f"{ROOT}/checks:/app/checks:ro","-e","GROWTH_REGISTER=/register/register.sqlite","-e","PYTHONPATH=/app",*extra,"autoforge-sandbox:local","python",*cmd,timeout=45)


def backup():
    folder = BASE/"backups"
    if len(list((BASE/"packages").glob("*.zip")))>=14 or len(list(folder.glob("*.afb")))>=18:
        raise OSError("Retention limit reached. Preserve the latest copy and rotate verified sets")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if run("docker","volume","inspect","--format","{{.Name}}","autoforge-a2_state")!="autoforge-a2_state":
        raise PermissionError("Existing A2 volume required")
    if not (BASE/"growth/register.sqlite").is_file():
        raise ValueError("Missing acquisition register")
    cmd = [*COMPOSE,"run","--rm","--no-deps","-T","-v",f"{folder}:/backup","-v",f"{ETC}/backup.key:/key:ro",
           "-e","BACKUP_KEY_FILE=/key","worker","python","vault.py"]
    target = "/backup/"+stamp+".afb"
    run(*cmd,"backup","/data/state.db",target,timeout=90)
    run(*cmd,"verify",target,timeout=90)
    growth("/run/copy.py","backup",stamp+".growth",backup=True)
    revision = run("git","rev-parse","HEAD")
    from checks import a2_enroll, a2_archive
    if a2_enroll.cloud() or ((BASE/"history.json").exists() and
                             trial.load(BASE/"history.json").get("guardian")=="serverless"):
        a2_archive.package(BASE/"packages",stamp,revision,folder)
        a2_enroll.drive("upload",stamp)
    else:
        run(sys.executable,"-m","checks.a2_archive",str(folder),stamp,revision,str(REMOTE),timeout=120)
    return stamp


def publish(data):
    save(BASE/"status/status.json",dict(data,heartbeat=int(time.time()),payments="Disabled"),0o644)


def shutdown(reason, power):
    errors = []
    def attempt(name, fn):
        try:
            return fn()
        except Exception as exc:
            errors.append(name)
            print("CRITICAL",name,type(exc).__name__,file=sys.stderr,flush=True)
    latch = BASE/"stopped"
    now = int(time.time())
    if not os.path.lexists(latch):
        attempt("latch",lambda:save(latch,dict(reason=reason,at=now)))
    final = BASE/"shutdown.json"
    if not final.exists():
        attempt("gate",lambda:publish(dict(funding="oci-trial",phase="drain",deadline=now+75,reason=reason)))
        attempt("drain",drain)
        attempt("freeze",lambda:run(*COMPOSE,"stop","edge","api",timeout=40))
        def checkpoint():
            if database("PRAGMA wal_checkpoint(TRUNCATE)") != "0":
                raise RuntimeError("Busy WAL")
        attempt("checkpoint",checkpoint)
        attempt("freeze worker",lambda:run(*COMPOSE,"stop","worker",timeout=30))
        stamp = attempt("BACKUP OR INDEPENDENT COPY FAILED",backup)
        attempt("final record",lambda:save(final,dict(at=now,reason=reason,backup=stamp,errors=errors)))
    attempt("deny restart",lambda:publish(dict(phase="stop",deadline=now,reason=reason)))
    attempt("service shutdown",lambda:run(*COMPOSE,"stop",timeout=50))
    stopped = attempt("power",lambda:stop_instance(power))
    if not stopped:
        print("CRITICAL OCI STOPPED unconfirmed. Inspect and stop manually.",file=sys.stderr)
    save(BASE/"power.json",dict(confirmed_stopped=bool(stopped),at=int(time.time()),errors=errors))
    return bool(stopped and not errors and final.exists() and not trial.load(final)["errors"])


def funded_snapshot(c, history, now):
    data = trial.evaluate(c, now, history["ceiling"] if history is not None else None)
    if history is not None and "currency" in data and data["currency"] != history.get("currency"):
        raise PermissionError("Funding currency changed or unbound. Require owner review")
    if history and "guard_deadline" in history and "deadline" in data:
        data["deadline"]=min(data["deadline"],history["guard_deadline"])
        data["shutdown"]=trial.lagos(data["deadline"])
        data["remaining_runtime_minutes"]=max(0,(data["deadline"]-now-1800)//60)
        if now>=data["deadline"]-1800:
            data.update(phase="stop",reason="Independent shutdown due")
    return data


def decide(c, history, now, power):
    if now < history["last"] or now >= history["deadline"] - 1800:
        raise PermissionError("Clock regression or prior authorization expired")
    if history.get("guardian")=="serverless":
        from checks import serverless
        power.bundle=serverless.load(history["identity"],now)
        unchanged = serverless.digest(power.bundle)==history["snapshot"]
        if c!=power.bundle["funding"] or (not unchanged and trial.instant(c["verified"])<=history["verified"]):
            raise PermissionError("Stale or conflicting approval")
        limits = dict(history)
        if not unchanged:
            limits.pop("guard_deadline",None)
        data=funded_snapshot(c,limits,now)
    else:
        data = funded_snapshot(c,history,now)
    if data["phase"] == "stop":
        raise PermissionError(data["reason"])
    if data["verified"] < history["verified"] or power.armed(data["deadline"]) is not True:
        raise PermissionError("Snapshot rollback or unverified OCI safeguard")
    if history.get("guardian")=="serverless":
        history["snapshot"]=serverless.digest(power.bundle)
        data["permit_until"]=power.until
    return data


def requested():
    return any(os.path.lexists(BASE/name) for name in ("stopped","requests/stop","shutdown.json"))


def pulse(power):
    if requested():
        return shutdown("Permanent stop or owner emergency",power)
    try:
        now = int(time.time())
        state = BASE/"history.json"
        h = trial.load(state)
        if (run("timedatectl","show","-p","NTPSynchronized","--value")!="yes"
                or h["revision"]!=run("git","rev-parse","HEAD") or run("git","status","--porcelain")
                or h["writer"]!=IDENTITY.read_text().strip()):
            raise PermissionError("Untrusted time, release or writer")
        from checks.a2_enroll import verify_runtime
        c = verify_runtime(h)
        data = decide(c,h,now,power)
        if h.get("guardian")!="serverless" and (not REMOTE.is_mount() or REMOTE.stat().st_dev == BASE.stat().st_dev):
            raise PermissionError("Missing independent recovery mount")
        h["guard_deadline"]=data["deadline"]
        data.update(resources(BASE),power="Signed external heartbeat",security="Private",scheduler="Suspended")
        h.update(last=now,unposted=c["unposted"],**{k:data[k] for k in ("deadline","ceiling","verified","currency","balance","hourly")})
        save(state,h)
        rows = run(*COMPOSE,"ps","--format","json")
        healthy = {r["Service"] for r in map(json.loads,rows.splitlines())
                   if r["State"]=="running" and r["Health"]=="healthy"}
        if healthy != {"worker","api","edge"}:
            attempts = [t for t in h["attempts"] if now-t < 3600]
            if len(attempts)>=3:
                raise RuntimeError("Recovery exhausted")
            h.update(attempts=attempts+[now])
            save(state,h)
            # Never bootstrap a fresh writer or silently substitute a new database.
            if run("docker","volume","inspect","--format","{{.Name}}","autoforge-a2_state")!="autoforge-a2_state":
                raise PermissionError("Missing original volume")
            if run(*COMPOSE,"run","--rm","--no-deps","-T","worker","python","-c",
                   "import os;print(os.path.getsize('/data/state.db')>0)")!="True":
                raise PermissionError("Missing original database")
            if time.time() >= min(data["deadline"]-1800,data.get("permit_until",float("inf"))) or requested():
                raise PermissionError("Stop pending")
            run(*COMPOSE,"up","-d","--force-recreate","--wait","--wait-timeout","90",timeout=120)
        if database("PRAGMA quick_check")!="ok":
            raise RuntimeError("Database check failed")
        if time.time() >= min(data["deadline"]-1800,data.get("permit_until",float("inf"))) or requested():
            raise PermissionError("Stop pending")
        data.update(worker="Healthy",backup=h.get("backup"))
        publish(data)
        if not 0<=now-h["copied"]<24*3600:
            raise PermissionError("Recovery evidence stale")
        if h.get("guardian")=="serverless" and now-h.get("drive_checked",0)>=3600:
            from checks.a2_enroll import drive
            drive("verify")
            h["drive_checked"]=now
        if now-h["copied"]>=12*3600:
            if len(list((BASE/"packages").glob("*.zip")))>=13 or len(list((BASE/"backups").glob("*.afb")))>=17:
                raise PermissionError("Retention threshold. Reserve space for final snapshot")
            h.update(backup=backup(),copied=now)
        if time.time() >= data.get("permit_until",float("inf")):
            raise PermissionError("Guardian receipt expired during supervision")
        if data["operation"]=="pre-launch" and data["phase"]!="hold":
            if time.time()-now>100 or requested():
                raise RuntimeError("Recheck funding after long operation")
            data["scheduler"]=growth("-m","checks.a2_tick")
            publish(data)
        save(state,h)
        return True
    except Exception as error:
        # Avoid copying command lines, local paths or OCIDs into the dashboard.
        reason = str(error) if isinstance(error,PermissionError) and error.errno is None else type(error).__name__
        return shutdown(reason,power)


def main(action):
    os.umask(0o077)
    os.environ.update(FORGE_SECRETS=str(ETC),A2_ROOT=str(BASE))
    from checks import a2_enroll
    if action=="preflight":
        return a2_enroll.preflight_host(sys.argv[2])
    if action in ("inspect","funding") and a2_enroll.cloud():
        c,data=a2_enroll.funding(int(time.time()))
        if (BASE/"history.json").exists():
            from checks.a2_funding import continuity
            h=a2_enroll.protected(BASE/"history.json")
            continuity(c,h)
            if requested() or time.time()>=h["deadline"]-1800:
                raise PermissionError("Prior authorization closed")
        print(json.dumps(data,indent=2))
        print("Evidence only. Verify remote permit and D1 status separately.")
        return
    if action=="inspect":
        history = BASE/"history.json"
        prior = trial.load(history) if history.exists() else None
        print(json.dumps(funded_snapshot(trial.load(ETC/"funding.json"),prior,int(time.time())),indent=2))
        if requested():
            print("STOPPED latch or emergency request present. No restart.")
        print("Estimates only. Use preflight and independent guard records for readiness.")
        return
    if action=="firewall":
        return firewall()
    if action=="funding":
        from checks.a2_funding import reconcile
        c=a2_enroll.protected(ETC/"funding.json")
        if (BASE/"history.json").exists():
            from checks.a2_funding import continuity
            continuity(c,a2_enroll.protected(BASE/"history.json"))
        print(json.dumps(reconcile(c,a2_enroll.protected(ETC/"rates.json"),int(time.time())),indent=2))
        return
    if action=="probe":
        print(resources(Path("/var/lib/docker")))
        return
    if action not in ("pulse","stop","backup","enroll","initialize"):
        raise ValueError("Expected inspect, firewall, probe, pulse, backup or stop")
    if action=="stop" and not os.path.lexists(BASE/"stopped"):
        # Signal the running pulse before waiting for its exclusive lock.
        save(BASE/"stopped",dict(reason="Owner stop",at=int(time.time())))
    with (BASE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if action=="initialize":
            return a2_enroll.initialize(sys.argv[2])
        if action=="enroll":
            return a2_enroll.enroll(sys.argv[2])
        if action=="backup":
            print(backup())
            return
        try:
            history = a2_enroll.protected(BASE/"history.json")
            power = a2_enroll.power_for(history)
        except (OSError,ValueError,KeyError,TypeError):
            power = Blocked()
        if not (pulse(power) if action=="pulse" else shutdown("Owner stop",power)):
            sys.exit(1)


if __name__=="__main__":
    try:
        main(sys.argv[1])
    except (PermissionError,ValueError,KeyError,FileNotFoundError) as exc:
        sys.exit("HOLD "+str(exc))
    except subprocess.CalledProcessError as exc:
        sys.exit("HOLD failed check "+str(exc.cmd[0]))
