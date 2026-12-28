"""Read-only lint for OCI CLI JSON. Matching output never enables launch."""
from datetime import datetime
import json
import sys
import time


def check(instance, schedule, target, now, deadline):
    shape = instance["shape-config"]
    if (not target.startswith("ocid1.instance.oc1.eu-frankfurt-1.") or instance["id"] != target
            or instance["display-name"] != "autoforge-production" or instance["shape"] != "VM.Standard.A2.Flex"
            or not instance["availability-domain"].endswith("-AD-1")
            or shape["ocpus"] != 1 or shape["memory-in-gbs"] != 8):
        raise ValueError("Verify region, AD, shape and exact instance OCID")
    if schedule is None:
        if instance["lifecycle-state"] != "STOPPED":
            raise ValueError("STOPPED has not been observed")
        return "STOPPED in supplied record only. Verify freshness and retained charges."
    if (schedule["action"] != "STOP" or schedule["state"] != "ACTIVE"
            or schedule["local-time-zone"] != "UTC" or schedule["resource-filters"] not in ([],None)
            or [entry["id"] for entry in schedule["resources"]] != [target]):
        raise ValueError("Require an active UTC STOP for exactly one static target")
    due = datetime.fromisoformat(schedule["time-next-run"].replace("Z","+00:00"))
    if due.tzinfo is None or not now < due.timestamp() <= deadline - 900:
        raise ValueError("STOP needs at least 15 minutes of completion margin")
    return "Static fields match. Cost, scope, recurrence, authority and execution still require independent review."


if __name__ == "__main__":
    target, instance, *extra = sys.argv[1:]
    with open(instance) as src:
        data = json.load(src)["data"]
    schedule, deadline = None, 0
    if extra:
        filename, epoch = extra
        with open(filename) as src:
            schedule = json.load(src)["data"]
        deadline = int(epoch)
    print(check(data,schedule,target,time.time(),deadline))
