# Independent shutdown and security

For the optional signed EUR trial, follow the [serverless owner procedure](ORACLE-DEPLOYMENT.md#serverless-trial--owner-procedure). The second host, POSIX copy, fixed initial permit and power drill below apply only to the original strict Linux mode.

## Independent power safety is a prerequisite

The six vendor pages below returned HTTP 403 from this research environment. Oracle's [CLI compute source](https://github.com/oracle/oci-cli/blob/a7f73eaa2035f6bffa01388e5d7674f7c946cb32/services/core/src/oci_cli_compute/generated/compute_cli.py) and CLI 3.99.1 distinguish immediate STOP from OS-assisted SOFTSTOP (up to 15 minutes). Oracle's [schedule resource](https://github.com/oracle/terraform-provider-oci/blob/97913b559673c7908bed8bf20d55b83dc8703b65/website/docs/r/resource_scheduler_schedule.html.markdown) and [schedule output](https://github.com/oracle/terraform-provider-oci/blob/97913b559673c7908bed8bf20d55b83dc8703b65/website/docs/d/resource_scheduler_schedule.html.markdown) describe UTC scheduling, static targets, filters, recurrence and next-run evidence. These sources do not establish free eligibility, exact effective permissions, successful scheduling or stopped A2 billing.

Oracle's [Python SDK schedule model](https://github.com/oracle/oci-python-sdk/blob/fd09bc92051d7fbe9e34c5fec6650c7fd91ec90e/src/oci/resource_scheduler/models/schedule.py) and CLI 3.99.1 identify the scheduler action as `STOP_RESOURCE`. The CLI schedule record uses `lifecycle-state`. The offline check requires an active UTC schedule, one exact static target, no parameters or filters, and a bounded window containing the next execution and ending by the deadline. Review the recurrence separately. Compute power actions use a different API.

- [Free FAQ](https://www.oracle.com/cloud/free/faq/) and [Free Tier](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm)
- [Stopped billing by resource](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/resource-billing-stopped-instances.htm) and [start and stop](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/howto-start-stop-instance.htm)
- [Resource Scheduler](https://docs.oracle.com/en-us/iaas/Content/resource-scheduler/home.htm) and [budgets](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/budgetsoverview.htm)


## Oracle Cloud Shell · read-only reconciliation

Use only existing authorized free access. The owner reported two ACTIVE stops and confirmed one static target. Keep both intact while investigating. The schedule SDK describes CRON and ICAL. The observed console projection instead has null Frequency and End, with Start equal to Next. The code recognizes this as one-time timing, without inferring identity. Full evidence needs explicit null recurrence details and end, no conflicting type, no last run, UTC, ACTIVE, STOP_RESOURCE, a single exact static target, no filters or parameters and an exact 2027-01-01 00:00 UTC execution. Recurring records require explicit bounded timing and recurrence fields and cannot satisfy enrollment. Missing fields, changing scope and competing actions fail closed. Verify raw field names on the actual account.

Copy the reviewed deploy/a2/inspect.sh to your existing private Cloud Shell directory, then run the following. Include every accessible compartment that can schedule this resource, including root. Compare the full instance ID to the console. Inspect tenancy-wide policies, installed agents, Functions, Events, scheduled scripts and other automatic starts separately. The script cannot see hidden compartments or third-party automation.

```bash
bash inspect.sh
export REGION=eu-frankfurt-1
read -r -p 'Verified instance OCID: ' ID
read -r -p 'Private directory printed by inspect.sh: ' WORK
for n in 1 2; do
  read -r -p "Schedule $n OCID: " SID
  oci resource-scheduler schedule get --region "$REGION" --schedule-id "$SID" --output json > "$WORK/detail-$n.json" || exit 1
  python3 -m json.tool "$WORK/detail-$n.json"
done
```

On trusted equipment with Python 3.11+ and the reviewed source, use private copies of the evidence and enter the same ID. The epoch is the minimum completion boundary for this diagnostic, not authorization to extend the stop. An earlier funding risk requires an earlier intervention.

```bash
read -r -p 'Local private evidence folder: ' WORK
read -r -p 'Verified instance OCID: ' ID
LIMIT=$(python3 -c 'from checks.a2_evidence import OWNER_STOP; print(OWNER_STOP+900)')
python3 -m checks.a2_evidence --inventory "$ID" "$LIMIT" "$WORK/instance.json" "$WORK"/list-*.json
```

Only if both detail records independently match the same exact OCID, UTC timestamp, action, static scope and one-time timing, record one keeper ID privately. With separate owner approval select **only the other ID** in Resource Scheduler → Schedules → Deactivate. Never delete either. Rerun the inventory and fetch the keeper again. Require exactly one active match and zero unresolved conflicts. If either is ambiguous leave both untouched and investigate.

## Mandatory independent authority

The guardian requires an **existing** continuously running Linux host outside the A2 failure domain. No new instance, laptop, interactive Cloud Shell session, ChatGPT account or GitHub job may serve as that host. No such resource or narrowly scoped OCI grant has been verified here. Without one use the supervised fallback below and do not arm or enroll.

Oracle [Core policy reference](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm) and [resource scheduler](https://docs.oracle.com/en-us/iaas/Content/resource-scheduler/home.htm) must be checked against the actual tenancy. Require independent administrative review of all inherited grants and supported conditions. The only acceptable actuator capability is SOFTSTOP on one original OCID, excluding start, reboot, terminate, creation, deletion and every other target. A general power permission may include START. If the provider cannot restrict it, **stop here**. There is no guessed policy statement. Never test scope by sending a prohibited action. The authority file records evidence and constrains local commands. It cannot inspect or narrow a provider grant.

After explicit approval only, use already authorized separate CLI profiles on the independent host. Profile autoforge-read needs instance GET plus schedule LIST and GET across all relevant compartments. Profile autoforge-stop must satisfy the exclusive capability above. Use distinct principals, protected existing CLI configuration, no default admin privileges, no keys on the VM. Verify provider pricing for API calls, logs, automation, connectivity and retention. Review the CLI [InstanceAction implementation](https://github.com/oracle/oci-cli/blob/a7f73eaa2035f6bffa01388e5d7674f7c946cb32/services/core/src/oci_cli_compute/generated/compute_cli.py). Confirm the names with the installed CLI help.

Before relying on it, separately approve a supervised maintenance drill with a real independent backup, no writers and ample credit. Observe the intended schedule's work request and independent instance GET until STOPPED. Never move the January deadline for testing, schedule START or create replacement resources. If a safe prior exercise cannot be established, stay disabled.

## Independent Linux host · prepare only after all gates

Use an independently verified, root-owned copy of the same approved revision in /opt/autoforge. Mount the **same existing authenticated private recovery filesystem** at /mnt/autoforge-recovery on both machines. Require a dedicated guard directory, restricted to those two hosts with compatible root identity mapping, short bounded I/O failure behavior and no web access. Keep signing and OCI credentials off the shared mount. Confirm the mount before writing anything.

```bash
cd /opt/autoforge
mountpoint -q /mnt/autoforge-recovery || exit 1
sudo install -d -m 700 /etc/autoforge-guard /var/lib/autoforge-guard /mnt/autoforge-recovery/guard
sudo sh -ec 'umask 077; cd /etc/autoforge-guard; if ! test -e signing.key; then openssl genpkey -algorithm ED25519 -out signing.key; fi; openssl pkey -in signing.key -pubout -out guard.pub'
sudo test -e /etc/autoforge-guard/authority.json || sudo install -m 600 deploy/a2/authority.json /etc/autoforge-guard/authority.json
sudoedit /etc/autoforge-guard/authority.json
python3 -B -c 'from checks.a2_evidence import OWNER_STOP; print(OWNER_STOP)'
sudo install -m 644 deploy/a2/autoforge-guard.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo python3 -B -m checks.a2_guard inspect
```

Set stop to the printed integer, target and schedule to the verified OCIDs, revision to the approved 40-character SHA, targets to an array containing just the target, actions to ["SOFTSTOP"], compartments to the complete list of compartment IDs including root. Only attest true to documented evidence. The approval phrase is AUTHORIZE ONE INSTANCE SOFTSTOP. Missing or broad scope blocks use. Transfer only guard.pub through an authenticated channel, compare its SHA-256 independently and pin it on the A2. Never make the signing key available on A2.

**Arming can cause a real shutdown.** Do this only at the enrollment step in the owner procedure with explicit authorization, once per writer. Check the current clock and the original OCI stop schedule first. The independent machine signs time-limited permits, monitors the target and stops issuing permits on risk. A missed initial request after 180 seconds or a later lost heartbeat initiates shutdown. A ten-minute drain budget leaves room for an OS-assisted stop. The guard dispatches early when it receives the matching completed shutdown request. Stop intent is persisted before dispatch. Only the read profile can confirm STOPPED. An ambiguous write is not replayed. Inspect both systems immediately after failures. Network outages or an unavailable guard can still prevent early power-off.

```bash
cd /opt/autoforge
sudo python3 -B -m checks.a2_guard arm
sudo systemctl enable --now autoforge-guard.timer
sudo systemctl status autoforge-guard.timer --no-pager
```

After an interrupted arm, inspect /var/lib/autoforge-guard/state.json before any action. Never recreate or edit a latched record. Only resume the timer for the same verified authority with the original approval. On an error, use the console fallback. Check the independent journal and state for confirmed=true. A local A2 process cannot verify its own loss of power.

## Supervised fallback and emergencies

**Ubuntu SSH, only for an enrolled A2 stack.** Use the authenticated owner emergency button, or request the permanent stop below. Do not wait on the host if an external stop deadline is imminent. For a VM without AutoForge data proceed directly to the owner console.

```bash
cd /opt/autoforge
sudo python3 -B -m checks.a2 stop
sudo cat /var/lib/autoforge-a2/shutdown.json /var/lib/autoforge-a2/power.json
```

An unconfirmed power state returns failure by design. The stop latch precedes all work. New claims stop, acquisition cannot start another tick, and active jobs get a 60-second drain plus a bounded query. The UI emergency also revokes grants and sessions. Freeze edge/API, checkpoint WAL, freeze worker, then snapshot using isolated one-shot jobs so a late writer cannot change the final copy. Unfinished claims stay recoverable. Check the final record and journal for CRITICAL errors. A failed archive or remote copy is urgent but never extends funding. Repeated calls retry service and power checks without repeating a completed shutdown archive. Never remove the latch to restart. No Linux halt, Docker stop or dashboard action establishes OCI STOPPED.

**Owner console emergency** — after confirming the target and protecting data where time permits, use Compute → Instances → autoforge-production → Stop. Allow graceful shutdown if safe. A forced stop risks data loss. Never terminate, remove storage or choose restart. If the console is unavailable and the owner specifically authorizes the action, the alternative below is for **Oracle Cloud Shell only**, using ID and REGION from section 1. It requests a graceful stop once. Do not run for routine testing.

```bash
set -eu
export REGION=eu-frankfurt-1
read -r -p 'Verified instance OCID: ' ID
oci compute instance get --region "$REGION" --instance-id "$ID" > before-stop.json
python3 - "$ID" <<'PY'
import json,sys
i=json.load(open("before-stop.json"))["data"]
if (i["id"]!=sys.argv[1] or i["display-name"]!="autoforge-production" or
    i["shape"]!="VM.Standard.A2.Flex" or i["lifecycle-state"]!="RUNNING"):
    raise SystemExit("Unexpected target or state. Check console.")
print(i["id"],i["availability-domain"],i["shape-config"])
PY
read -r -p 'After independent comparison type the exact OCID to request SOFTSTOP: ' confirm
test "$confirm" = "$ID"
oci compute instance action --region "$REGION" --instance-id "$ID" --action SOFTSTOP
```

**Oracle Cloud Shell, read only** — independently verify with a separate authorized observer. Repeat read only as needed, up to the safe cutoff. Escalate an unconfirmed state immediately in the console. Inventory retained boot and block volumes, backups, object copies, IP reservations, network gateways, egress, log retention and unused resources across regions. Check actual subsequent charges and the promotion end. Owner approval is required for any disposal.

```bash
oci compute instance get --region "$REGION" --instance-id "$ID" --query 'data."lifecycle-state"' --raw-output
```

After separate authorization, an independent operator on a trusted machine with the reviewed source and an existing read-only OCI CLI session can run the following instead of repeating manual queries. Use Python 3.11 or newer. Keep all CLI credentials off the VM. The observer only issues instance GET requests, up to three attempts with a ten-second timeout each. It checks the exact Frankfurt OCID, AD, name, A2 configuration and lifecycle. A failure or non-STOPPED result requires immediate manual review. Do not schedule this command on the target.

```bash
read -r -p 'Independently verified Frankfurt instance OCID: ' ID
python3 -m checks.a2_evidence --observe "$ID"
```
