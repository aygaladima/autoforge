"""Read-only checks for a trusted operator machine. Never grants runtime permission."""
from datetime import datetime
import json
import re
import subprocess
import sys
import time

from trial import load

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
    if not timestamp(schedule["time-starts"]) <= due < timestamp(schedule["time-ends"]) <= deadline:
        raise ValueError("Require an explicit schedule window bounded by the deadline")
    return "Static fields match. Cost, scope, recurrence, authority and execution still require independent review."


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
    if len(sys.argv)==3 and sys.argv[1]=="--observe":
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
