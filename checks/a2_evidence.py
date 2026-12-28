"""Read-only checks for a trusted operator machine. Never grants runtime permission."""
from datetime import datetime
import json
import re
import subprocess
import sys
import time

from trial import load, instant

OWNER_STOP = instant("2027-01-01T00:00:00Z")

REGION = "eu-frankfurt-1"


def validate_id(target):
    if not re.fullmatch(r"ocid1\.instance\.oc1\.eu-frankfurt-1\.[a-z0-9]+", target):
        raise ValueError("Expected a Frankfurt instance OCID")


def validate_instance(instance, target):
    validate_id(target)
    shape = instance["shape-config"]
    if (instance["id"] != target or instance["display-name"] != "autoforge-production"
            or instance["shape"] != "VM.Standard.A2.Flex"
            or not instance["availability-domain"].endswith("-AD-1")
            or isinstance(shape["ocpus"], bool) or shape["ocpus"] != 1 or shape["memory-in-gbs"] != 8):
        raise ValueError("Verify region, AD, shape and exact instance OCID")


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Missing schedule timestamp")
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0:
        raise ValueError("Require UTC schedule timestamps")
    return dt.timestamp()


def classify(row):
    """An explicit empty recurrence is different from an omitted field."""
    if "Frequency" in row:
        row = projection(row)
    required = ("recurrence-details","time-ends","time-starts","time-next-run")
    if not all(k in row for k in required):
        return "ambiguous"
    try:
        start, due = timestamp(row["time-starts"]), timestamp(row["time-next-run"])
        end = None if row["time-ends"] is None else timestamp(row["time-ends"])
    except (TypeError, ValueError):
        return "malformed"
    if start > due or (end is not None and end <= due):
        return "malformed"
    rule, kind = row["recurrence-details"], row.get("recurrence-type")
    if rule is None:
        if end is None and start == due and kind is None and row.get("time-last-run") is None:
            return "one-time"
        return "ambiguous"
    if not isinstance(rule,str) or not rule.strip():
        return "malformed"
    if kind not in ("ICAL","CRON") or end is None:
        return "ambiguous"
    return "recurring"


def projection(row):
    # Owner console query. No OCID or resource scope can be inferred from it.
    fields = dict(Action="action",End="time-ends",Frequency="recurrence-details",
                  Name="display-name",Next="time-next-run",Start="time-starts",
                  Status="lifecycle-state",Timezone="local-time-zone")
    if set(row)!=set(fields):
        raise ValueError("Incomplete or ambiguous projection")
    return {name:row[key] for key,name in fields.items()}


def check(instance, schedule, target, now, deadline):
    validate_instance(instance, target)
    if schedule is None:
        if instance["lifecycle-state"] != "STOPPED":
            raise ValueError("STOPPED has not been observed")
        return "STOPPED in supplied record only. Verify freshness and retained charges."
    resources = schedule["resources"]
    if (schedule["action"] != "STOP_RESOURCE" or schedule["lifecycle-state"] != "ACTIVE"
            or schedule["local-time-zone"] != "UTC" or schedule["resource-filters"] not in ([],None)
            or not isinstance(resources, list) or len(resources) != 1 or resources[0]["id"] != target
            or resources[0].get("parameters") not in (None, [])
            or schedule.get("last-run-status") not in (None,"SUCCEEDED")):
        raise ValueError("Require an active UTC STOP_RESOURCE for exactly one static target")
    due = timestamp(schedule["time-next-run"])
    if not now < due <= deadline - 900:
        raise ValueError("STOP needs at least 15 minutes of completion margin")
    if classify(schedule) == "one-time":
        return "One-time STOP_RESOURCE fields match. Check all schedules and authority separately."
    if classify(schedule) != "recurring" or not timestamp(schedule["time-starts"]) <= due < timestamp(schedule["time-ends"]) <= deadline:
        raise ValueError("Require an explicit schedule window bounded by the deadline")
    return "Static fields match. Cost, scope, recurrence, authority and execution still require independent review."


def reconcile(instance, rows, target, now, deadline):
    """Fail closed on incomplete scope. Never use a name-filtered listing."""
    validate_instance(instance,target)
    if not isinstance(rows,list):
        raise ValueError("Expected complete schedule collection")
    candidates, seen, problems = [], set(), []
    for row in rows:
        sid = row["id"]
        if not sid or sid in seen:
            raise ValueError("Repeated or missing schedule ID")
        seen.add(sid)
        state = row["lifecycle-state"]
        if state in ("INACTIVE","DELETED"):
            continue
        if state!="ACTIVE" or row["resource-filters"] not in (None,[]) or not row["resources"]:
            problems.append("unresolved dynamic or changing scope")
            continue
        ids = [r["id"] for r in row["resources"]]
        if target not in ids:
            if row["display-name"]=="autoforge-trial-safety-stop":
                problems.append("wrong target")
            continue
        if row["action"]!="STOP_RESOURCE":
            problems.append("competing START or other automation")
            continue
        kind = classify(row)
        if kind!="one-time":
            problems.append(kind+" schedule")
            continue
        check(instance,row,target,now,deadline)
        if (timestamp(row["time-next-run"])!=OWNER_STOP or
                row["display-name"]!="autoforge-trial-safety-stop"):
            problems.append("unexpected stop date or name")
        candidates.append(sid)
    if len(candidates)>1:
        problems.append("duplicate active STOP schedules")
    elif not candidates:
        problems.append("no verified one-time STOP")
    if problems:
        raise ValueError(", ".join(problems))
    return candidates[0]


def observe(target, wait=time.sleep):
    """Bounded independent readback after an authorized stop. Never issue a power action."""
    validate_id(target)
    for attempt in range(3):
        if attempt:
            wait(5)
        try:
            result = subprocess.run(["oci","compute","instance","get","--region",REGION,
                                     "--instance-id",target,"--output","json","--no-retry"],
                                    stdin=subprocess.DEVNULL,capture_output=True,timeout=10,check=True)
        except (subprocess.TimeoutExpired,subprocess.CalledProcessError):
            continue
        instance = json.loads(result.stdout)["data"]
        validate_instance(instance,target)
        state = instance["lifecycle-state"]
        if state == "STOPPED":
            return "Observed STOPPED on the specified instance. Check retained charges separately."
        if state != "STOPPING":
            break
    raise RuntimeError("STOPPED unconfirmed. Check the Oracle console immediately.")


if __name__ == "__main__":
    from pathlib import Path
    if len(sys.argv)==3 and sys.argv[1]=="--projection":
        row = projection(load(Path(sys.argv[2])))
        print(classify(row), "timing only. Target, scope and conflicts unverified.")
    elif len(sys.argv)>=6 and sys.argv[1]=="--inventory":
        target,epoch,instance,*files=sys.argv[2:]
        rows=[]
        for name in files:
            page=load(Path(name))
            if page.get("opc-next-page"):
                raise ValueError("Incomplete listing")
            data=page["data"]
            rows.extend(data["items"] if isinstance(data,dict) else data)
        reconcile(load(Path(instance))["data"],rows,target,time.time(),int(epoch))
        print("One matching STOP in supplied inventory. Verify all compartments independently.")
    elif len(sys.argv)==3 and sys.argv[1]=="--observe":
        print(observe(sys.argv[2]))
    elif len(sys.argv) in (3,5):
        target, instance, *extra = sys.argv[1:]
        data = load(Path(instance))["data"]
        schedule, deadline = None, 0
        if extra:
            filename, epoch = extra
            schedule = load(Path(filename))["data"]
            if not isinstance(schedule,dict):
                raise ValueError("Missing schedule")
            deadline = int(epoch)
        print(check(data,schedule,target,time.time(),deadline))
    else:
        sys.exit("Use --observe OCID or OCID instance.json [schedule.json deadline_epoch]")
