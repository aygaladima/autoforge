"""Independent Linux observer. Never install OCI or signing credentials on the A2."""
import fcntl
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time

from checks.a2 import save
from checks.a2_evidence import REGION, OWNER_STOP, reconcile, validate_id, validate_instance
import trial

HOME = Path("/etc/autoforge-guard")
STATE = Path("/var/lib/autoforge-guard")
CHANNEL = Path("/mnt/autoforge-recovery/guard")


def require(condition, message):
    if not condition:
        raise PermissionError(message)


def protected(path):
    info = path.lstat()
    require(path.is_file() and not path.is_symlink() and info.st_uid==0 and not info.st_mode & 0o077,
            "Expected root-only file "+path.name)
    return trial.load(path)


def scope(c):
    validate_id(c["target"])
    # Capability evidence is an external prerequisite, never an IAM policy generator.
    require(re.fullmatch("[0-9a-f]{40}",c["revision"]) and c["schedule"]
            and c["actions"]==["SOFTSTOP"] and c["targets"]==[c["target"]]
            and c["compartments"] and isinstance(c["compartments"],list)
            and len(set(c["compartments"]))==len(c["compartments"])<=8
            and all(v.startswith("ocid1.compartment.") or v.startswith("ocid1.tenancy.") for v in c["compartments"])
            and all(c[k] is True for k in ("independent_reader","no_extra_cost","all_compartments",
                                         "no_other_automation","effective_scope_verified","supervised_drill"))
            and c["approval"]=="AUTHORIZE ONE INSTANCE SOFTSTOP"
            and c["stop"]==OWNER_STOP, "Missing or broad authority. Supervised stop only")


def cli(*args, write=False):
    profile = "autoforge-stop" if write else "autoforge-read"
    result=subprocess.run(["oci",*args,"--profile",profile,"--region",REGION,"--no-retry","--output","json"],
                          check=True,capture_output=True,stdin=subprocess.DEVNULL,timeout=10)
    if not write:
        page=json.loads(result.stdout)
        require(not page.get("opc-next-page"),"Incomplete result")
        return page["data"]


def read(target):
    instance=cli("compute","instance","get","--instance-id",target)
    validate_instance(instance,target)
    return instance


def schedules(c, now, deadline):
    instance=read(c["target"])
    require(instance["lifecycle-state"]=="RUNNING","Instance not running")
    rows=[]
    for compartment in c["compartments"]:
        data=cli("resource-scheduler","schedule","list","--compartment-id",compartment,"--all")
        rows.extend(data["items"] if isinstance(data,dict) else data)
    sid=reconcile(instance,rows,c["target"],now,deadline)
    require(sid==c["schedule"],"Schedule ID changed")
    record=cli("resource-scheduler","schedule","get","--schedule-id",sid)
    require(reconcile(instance,[record],c["target"],now,deadline)==sid,"Schedule readback mismatch")


def stop(c, previous, now):
    """Persist before dispatch. Never retry an ambiguous mutation blindly."""
    scope(c)
    target=c["target"]
    result=dict(previous,latched=True,checked=now,confirmed=False)
    save(STATE/"state.json",result)
    instance=read(target)
    if instance["lifecycle-state"]=="RUNNING" and not previous.get("sent"):
        result["sent"]=now
        save(STATE/"state.json",result)
        cli("compute","instance","action","--instance-id",target,"--action","SOFTSTOP",write=True)
    result["confirmed"]=read(target)["lifecycle-state"]=="STOPPED"
    save(STATE/"state.json",result)
    if not result["confirmed"]:
        raise RuntimeError("STOPPED unconfirmed. Verify immediately with independent observer")
    return result


def sign(payload):
    import base64
    save(STATE/"message",payload)
    raw=subprocess.check_output(["openssl","pkeyutl","-sign","-rawin","-inkey",HOME/"signing.key",
                                 "-in",STATE/"message"],timeout=5)
    save(CHANNEL/"permit.json",dict(message=payload,signature=base64.b64encode(raw).decode()),0o644)


def step(c, old, now):
    scope(c)
    require(old["target"]==c["target"] and old["schedule"]==c["schedule"],"Control identity changed")
    if old.get("latched"):
        if old.get("confirmed") and read(c["target"])["lifecycle-state"]=="STOPPED":
            return
        return stop(c,old,now)
    limit=old["deadline"]
    # A completed local freeze can end the drain early. It can never change
    # the authorized target or issue a START, and it cannot cancel a latch.
    if now>=limit-900:
        return stop(c,old,now)
    completed=False
    try:
        if CHANNEL.parent.is_mount():
            notice=trial.load(CHANNEL/"request.json")
            completed=(notice["mode"]=="stop" and 0<=now-notice["at"]<180
                       and all(notice[k]==c[k] for k in ("target","schedule","revision")))
    except (KeyError,ValueError,OSError,TypeError,RecursionError):
        pass
    if completed:
        return stop(c,old,now)
    if "drain" in old:
        if now>=min(old["drain"]+600,limit-900) or now<old["checked"]:
            return stop(c,old,now)
        raise RuntimeError("Stop latched. Waiting for bounded backup drain")
    try:
        require(old["checked"]<=now and now<limit-1800, "Deadline or clock")
        require(CHANNEL.parent.is_mount(),"No independent exchange")
        if not old.get("active") and not (CHANNEL/"request.json").exists() and now-old["checked"]<180:
            return
        request=trial.load(CHANNEL/"request.json")
        require(request["target"]==c["target"] and request["revision"]==c["revision"] and request["schedule"]==c["schedule"]
                and 0<=now-request["at"]<180 and request["mode"]=="running","Loss of writer heartbeat")
        require(type(request["deadline"]) is int and request["deadline"]<=now+trial.DAY,
                "Invalid billing horizon")
        limit=min(limit,request["deadline"],OWNER_STOP)
        require(now<limit-1800,"Early deadline")
        schedules(c,now,OWNER_STOP+900)
        sign(dict(target=c["target"],revision=c["revision"],schedule=c["schedule"],
                  issued=now,deadline=limit,stop=OWNER_STOP))
        save(STATE/"state.json",dict(old,checked=now,deadline=limit,active=True))
    except Exception:
        # A separate host persists the countdown even if the VM or its mount dies.
        risk=dict(old,checked=now,deadline=limit,drain=old.get("drain",now))
        save(STATE/"state.json",risk)
        if now>=min(risk["drain"]+600,limit-900) or now<old["checked"]:
            return stop(c,risk,now)
        raise


def main(action):
    os.umask(0o077)
    c=protected(HOME/"authority.json")
    scope(c)
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        now=int(time.time())
        path=STATE/"state.json"
        if action=="inspect":
            schedules(c,now,OWNER_STOP+900)
            print("Live read-only inventory matches. No power action or enrollment.")
        elif action=="arm":
            require(not os.path.lexists(path) and not os.path.lexists(CHANNEL/"request.json")
                    and not os.path.lexists(CHANNEL/"permit.json"),"Existing guard state. Do not re-arm")
            require(now<OWNER_STOP-1800 and CHANNEL.parent.is_mount(),"Deadline or exchange unavailable")
            schedules(c,now,OWNER_STOP+900)
            require(subprocess.check_output(["timedatectl","show","-p","NTPSynchronized","--value"],
                                             text=True,timeout=5).strip()=="yes","Guard requires synchronized time")
            save(path,dict(target=c["target"],schedule=c["schedule"],checked=now,deadline=OWNER_STOP))
        elif action=="watch":
            old=protected(path)
            if not old.get("latched") and "drain" not in old:
                try:
                    require(subprocess.check_output(["timedatectl","show","-p","NTPSynchronized","--value"],
                                                    text=True,timeout=5).strip()=="yes","Guard clock failure")
                except Exception:
                    save(path,dict(old,drain=now))
                    raise
            step(c,old,now)
        else:
            raise ValueError("Use arm or watch")


if __name__=="__main__":
    main(sys.argv[1])
