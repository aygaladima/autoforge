# AutoForge on the existing Frankfurt A2 · 28 December 2026

**Current decision — keep persistent launch disabled.** The VM can consume credits right now even with no application. Check the promotion and retained costs immediately. If the account, available credits or safe deadline cannot be confirmed, preserve existing data and use the owner's emergency procedure below. This branch cannot turn off a VM. No public endpoint, sale, provider test, marketing dispatch, cloud upgrade or additional spending is authorized. The January 8, 2027 Lagos handover date has no billing significance.

This is the only A2 workflow. The owner reported Ubuntu 24.04, ARM64, 1 OCPU, 8 GB, 50 GB boot disk, Docker 29.10.2, Compose 5.8.1 and working SSH. No server access or independent evidence was available during development. Leave Docker, original OCI iptables rules, netfilter-persistent, networking and SSH installed as they are. Never activate UFW. Do not run A1 setup, the generic private lifecycle, the compact demo timer or a payment overlay here.

## 1 · Owner console and Oracle Cloud Shell

Use the existing tenancy and Frankfurt region. Locate **Compute → Instances → autoforge-production**. Match the exact compartment and OCID, region, AD-1, shape and boot volume against the original creation record. Use the console's trusted browser connection for this step. Do not paste identifiers, credentials, tenancy exports or keys into chat or Git. Cloud Shell is optional and only for existing eligible access confirmed within budget. The commands in this section do not require SSH.

```bash
umask 077
export REGION=eu-frankfurt-1
read -r -p 'Existing autoforge-production instance OCID: ' ID
case "$ID" in ocid1.instance.oc1.eu-frankfurt-1.*) ;; *) echo 'Wrong region or type'; exit 1;; esac
WORK=$(mktemp -d)
cd "$WORK" || exit 1
oci compute instance get --region "$REGION" --instance-id "$ID" --output json > instance.json &&
python3 - <<'PY'
import json
i=json.load(open("instance.json"))["data"]
print(*(i[k] for k in ("id","display-name","availability-domain","shape","shape-config","lifecycle-state")),sep="\n")
PY
```

Check **Billing & Cost Management**, the promotion/credit balance and expiration shown on the account, subscription type and any welcome or extension notices. Use authoritative provider dates with timezone, never an instance date. Compare Cost Analysis across **all** regions and compartments and the latest usage export with the trial balance. Include rate changes, any taxes, pending usage, storage performance units, reserved capacity, IPs, network egress, backups, object storage, monitoring and other services. Check eligible compute and memory rates separately and sum them for this VM. Ask Oracle through existing free support if scope, currency, usage lag, expiration or upgrade status is unclear. Do not authorize paid support. Never assume a budget alert is a spending cap.

**Trust gate before SSH or secrets.** From an independently authenticated existing serial console session on that exact VM, run the following on Ubuntu. If serial access is unavailable use a trusted provider console record of the same public host key or obtain trusted provider assistance. A second SSH connection or ssh-keyscan alone cannot verify identity.

```bash
sudo ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Compare the full SHA256 fingerprint out of band to the SSH client prompt and existing known-host entry. Stop on any mismatch. Do not delete a conflicting entry blindly. Only after a match, pin that key and require strict host checking. Keep SSH restricted to the authorized owner source. Leave the Docker socket and 8080, 8443, 9443 inaccessible from the Internet.

## 2 · Independent power safety is a prerequisite

The six vendor pages below returned HTTP 403 from this research environment. Oracle's [CLI compute source](https://github.com/oracle/oci-cli/blob/a7f73eaa2035f6bffa01388e5d7674f7c946cb32/services/core/src/oci_cli_compute/generated/compute_cli.py) and CLI 3.99.1 distinguish immediate STOP from OS-assisted SOFTSTOP (up to 15 minutes). Oracle's [schedule resource](https://github.com/oracle/terraform-provider-oci/blob/97913b559673c7908bed8bf20d55b83dc8703b65/website/docs/r/resource_scheduler_schedule.html.markdown) and [schedule output](https://github.com/oracle/terraform-provider-oci/blob/97913b559673c7908bed8bf20d55b83dc8703b65/website/docs/d/resource_scheduler_schedule.html.markdown) describe UTC scheduling, static targets, filters, recurrence and next-run evidence. These sources do not establish free eligibility, exact effective permissions, successful scheduling or stopped A2 billing.

Oracle's [Python SDK schedule model](https://github.com/oracle/oci-python-sdk/blob/fd09bc92051d7fbe9e34c5fec6650c7fd91ec90e/src/oci/resource_scheduler/models/schedule.py) and CLI 3.99.1 identify the scheduler action as `STOP_RESOURCE`. The CLI schedule record uses `lifecycle-state`. The offline check requires an active UTC schedule, one exact static target, no parameters or filters, and a bounded window containing the next execution and ending by the deadline. Review the recurrence separately. Compute power actions use a different API.

- [Free FAQ](https://www.oracle.com/cloud/free/faq/) and [Free Tier](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm)
- [Stopped billing by resource](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/resource-billing-stopped-instances.htm) and [start and stop](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/howto-start-stop-instance.htm)
- [Resource Scheduler](https://docs.oracle.com/en-us/iaas/Content/resource-scheduler/home.htm) and [budgets](https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/budgetsoverview.htm)

1. Obtain current evidence that the specific schedule, executions, IAM, logs, verification and retained services introduce no additional expense. Verify the exact API operation permissions, resource conditions and inherited grants with Oracle. Require STOP on this single OCID only, without START, creation, deletion, other resource actions or unrelated targets. If a power verb also permits START or broader actions, reject it. No guessed IAM policy, dynamic group, instance principal, administrator key or cloud configuration on this VM.
2. Only after those checks and explicit approval, in **Resource Scheduler → Schedules** select the existing compartment, action **STOP**, static resource by exact instance OCID, UTC, no filters, no START. Select one execution if supported or bound recurrence to exactly one occurrence. Verify first and last occurrence in preview. If unsupported or ambiguous stop here. Require execution by the computed deadline minus 15 minutes, with application drain starting 30 minutes before the deadline. Set the schedule earlier when needed, never later to accommodate a backup. Use the earlier effective limit including the 24-hour freshness cutoff. A newly discovered earlier risk requires immediate supervised intervention. Never auto-extend a schedule.
3. In **Cloud Shell**, with the variables above, read back an already authorized schedule. Confirm active lifecycle, UTC, next action, single target, start/end, recurrence, no previous errors and absence of competing starts in the tenancy. Keep the JSON local.

```bash
read -r -p 'Reviewed STOP schedule OCID: ' SID
oci resource-scheduler schedule get --region "$REGION" --schedule-id "$SID" --output json > schedule.json &&
python3 -m json.tool schedule.json
```

Optional on a private trusted machine with the reviewed source and both exported files, run the structural check below. Enter the numeric UTC deadline from inspect. Missing or differently named provider fields require review. It cannot authorize operation.

```bash
read -r -p 'Existing instance OCID: ' ID
read -r -p 'UTC deadline epoch seconds: ' DEADLINE
python3 -m checks.a2_evidence "$ID" instance.json schedule.json "$DEADLINE"
```

4. Separately authorize a supervised stop exercise with a verified independent backup, no writers, enough credits and a person watching the console. Observe the scheduler execution result, then independently refresh Compute → Instances using a separate read-only observer. Re-read the lifecycle in Cloud Shell below. Record UTC, OCID, action result and the readback privately. Review delayed billing again. Never automatically start the VM. If it fails use the emergency procedure. Do not run this test merely to validate the software.
5. A subsequent reviewed implementation must bind a narrowly authorized early stop and independent reader, validate the live schedule before each start and pulse, and enroll one approved writer. A fixed schedule alone cannot handle early depletion. The shipped adapter always denies launch, has no credential or activation flag and cannot issue a real STOP. After the VM stops it cannot verify itself.

## 3 · Ubuntu SSH terminal after trust and owner merge

The original reviewed checkout was c74de083422be5a44d209e527285ec1a86291fb3. Keep local work. Enter the full new approved main SHA copied independently from GitHub after merge. Verify existing ownership first. Run Git as the trusted checkout owner. Do not make a user-writable checkout into a root service. If it is user-owned, have the administrator review and place a clean root-owned copy at the same path while retaining the original separately. Do not run these blocks against modified files.

```bash
set -eu
cd /opt/autoforge
git status --short --branch
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
test "$(git remote get-url origin)" = https://github.com/aygaladima/autoforge.git
read -r -p 'Approved 40-character merged main SHA: ' APPROVED
git fetch origin main
test "$(git rev-parse origin/main)" = "$APPROVED"
git merge-base --is-ancestor c74de083422be5a44d209e527285ec1a86291fb3 "$APPROVED"
git merge --ff-only "$APPROVED"
test "$(git rev-parse HEAD)" = "$APPROVED"
uname -m
nproc
lscpu
free -h
df -h /var/lib/docker /var/lib
docker info --format '{{.Architecture}} {{.NCPU}} CPUs {{.MemTotal}} bytes {{.CgroupVersion}} cgroup'
timedatectl show -p NTPSynchronized
systemctl is-enabled docker netfilter-persistent
sudo python3 -B -m checks.a2 firewall
sudo python3 -B -m checks.a2 probe
```

The firewall comparison is read-only. Inspect IPv4 and IPv6 privately. It groups repeated append rules by table and exact text and compares saved rules to active multiplicity. Also compare chain policies, ordering and counters with `sudo iptables-save`, `sudo ip6tables-save`, `sudo iptables -S` and the provider image baseline. Docker-created chains and different tables can look similar. Review `sudo journalctl -b -u netfilter-persistent -u docker` for duplicate append hooks. Preserve metadata, iSCSI, link-local, established sessions, SSH and Docker protections. No live duplicates were observable here. Never flush, replay, deduplicate, save Docker chains over the provider file or edit remotely on suspicion. If confirmed, obtain separate change approval and independent console rollback access, preserve root-only copies of live and persisted rules, correct only the proven duplicate source and validate with a second SSH session and a supervised reboot before accepting persistence.

**Stage only** after approval of a clean, root-owned tree, normal rootful Docker without UID remapping, trusted host and billing check. The one-time script refuses existing state, ignored/untracked content or writable source. No secrets, timers, containers or cloud changes are activated. If partly staged, inspect and preserve the state before continuing.

```bash
cd /opt/autoforge
sudo bash deploy/a2/stage.sh "$APPROVED"
sudoedit /etc/autoforge-a2/funding.json
sudo python3 -B -m checks.a2 inspect
```

## 4 · Funding worksheet

Keep the template disabled until evidence exists. Missing facts stay null. Use a root-only file, with no OCIDs, personal data or secrets. For a **calculation only**, set funding to `oci-trial`, account to `trial-not-upgraded` only after verification, currency to the verified hosting unit (`EUR` or `USD`) and inventory_complete to true only after inventory. Operation is private or pre-launch (offline editorial work only). The shape is fixed. Disabled, migration-only, private-linux, oci-always-free and aws-trial grant no A2 runtime. A1 retains [its own policy](OCI-A1.md). AWS has no authorized deployment.

|Owner field|Evidence or unit|
|---|---|
|activated, expires|Actual promotion start and end, in UTC YYYY-MM-DDTHH:MM:SSZ|
|verified|Oldest reliable billing snapshot time across the inventory, never the time of copying stale data|
|authorized_until, stop_by|Owner funding authorization end and independent STOP completion ceiling, both UTC within the promotion|
|balance|Confirmed remaining promotional credits at verified|
|compute_hour, storage_hour, network_hour, other_hour|Upper-bound hosting costs per hour including all shared usage. Enter an explicit zero only if confirmed. If no defensible bound exists leave disabled.|
|unposted, reserve|Additional outstanding exposure and positive cash-equivalent promotional safety margin in the hosting currency|
|recovery_checked|UTC time of last independent restore drill or null|

One currency applies to the entire snapshot, including balance, compute, storage, network, other usage, outstanding costs, reserve and hourly and daily estimates. Verify every line in that unit before attesting to a complete inventory. If a rate is quoted only in another currency, leave funding disabled until Oracle confirms a same-unit rate. The controller rejects currency overrides and annotated amounts. It cannot detect an incorrectly labeled bare number. Keep accounts separate. The enrolled history must pin the same currency. An absent or changed binding requires reviewed re-enrollment. Never edit history to bypass this check. Storefront products and payments remain USD.

A displayed usage period is a reporting range. Leave activation, expiration, verification time, account type and rates unknown until independently confirmed. Never extrapolate hourly rates from a partial balance change.

All amounts are quoted plain nonnegative decimal strings with up to eight decimal places. No currency conversion. Round costs upward and balance downward. Refresh sooner than 23½ hours, immediately on changes. Never advance verified without new evidence. Inspect shows the hypothetical calculation, with WAT dates, UTC epoch seconds and a separate power denial. Inspect cannot restart services.

The controller charges 150% of the summed estimate, subtracts 48 hours of delayed usage plus unposted charges and reserves the larger of the owner's buffer or 24 more hours. If evidence lags further, increase unposted or stop. The earliest of expiration less 72 hours, buffered depletion, funding authority and approved stop is pinned across pulses. The 24-hour freshness ceiling can move only with new evidence before shutdown begins. A backward clock, lost NTP, expired previous permission, changed account, stale or invalid evidence fail closed. No budget, manual estimate, alarm or scheduler guarantees a hard monetary limit.

At seven days review migration. At five days require a restore attestation less than 24 hours old or stop. Within one day of the pinned ceiling (normally four days before expiry), stop intake, new payment jobs and offline drafts. Already queued work can finish. Start shutdown at least 30 minutes before the effective deadline. If there is no safe window left, act immediately. Warnings and estimates are local only.

## 5 · Disposable native qualification on Ubuntu

Only after verified fingerprint, account approval for the bounded use of existing credits, adequate storage and confirmed zero additional charges for downloads and traffic. Use a clean private build tree with no active stack or existing local tags to overwrite. These steps require registry, Debian and Python network access on first build. Do not perform them on a live writer. No new host is needed. If an approved Python 3.12 environment with venv is unavailable stop and resolve that prerequisite separately.

```bash
set -eu
cd /opt/autoforge
test "$(uname -m)" = aarch64
test -z "$(docker ps -q)"
for image in autoforge-sandbox:local autoforge-worker:local; do
  if docker image inspect "$image" >/dev/null 2>&1; then echo "Preserve existing $image"; exit 1; fi
done
QUAL=$(mktemp -d)
python3 -m venv "$QUAL/tools"
. "$QUAL/tools/bin/activate"
python -m pip install --only-binary=:all: --require-hashes -r requirements-linux-arm64.lock
EDGE=$(awk '/image: nginx:/{print $2}' compose.private.yaml)
docker pull --platform linux/arm64 "$EDGE"
docker build --no-cache --platform linux/arm64 -t autoforge-sandbox:local .
docker build --no-cache --platform linux/arm64 -f Dockerfile.worker -t autoforge-worker:local .
python -m unittest discover
bash checks/a2-smoke.sh
bash checks/compact-smoke.sh
python checks/compact.py
docker system df
free -h
df -h /var/lib/docker
```

Capture OS and Docker CPU counts, actual cgroup quotas, memory.peak, tmpfs, disk, measured order timings, image IDs and any kernel OOM events. Require native linux/arm64, enforced cgroup v2, no swap inside the limited containers and successful cold conversion and restoration. A Linux CPU quota is not an OCPU measurement.

|Service|CPU quota|MiB limit|
|---|---:|---:|
|Loopback TLS edge|0.10|192|
|Private API|0.20|768|
|Offline worker with LibreOffice|0.60|2048|
|Short offline acquisition tick|0.10|384|

The sum is 1.00 CPU and 3,392 MiB, before system overhead, builds, transient backup jobs and page cache. CPU contention is possible. The probe requires at least one visible CPU, 6 GiB total memory, 1 GiB available and both 4 GiB and 10% disk free. These are rejection thresholds, not measured minimums. Reserve additional space for growing SQLite data, two recovery copies, system updates and rollback. Test restoration with the actual data size before relying on a 256 MiB worker scratch volume. If it outgrows the limit, pause and requalify an encrypted scratch path before continuing.

## 6 · What stays off and how supervision works

**Stop here for installation.** The stage script does not create a writer history, turn on a timer, issue certificates, initialize secrets, enable offers or grant operation. Do not handwrite history, remove latches or run Compose up. Only a subsequent approved release after independent shutdown verification may enroll a revision, machine ID, original database volume, authorization ceiling, monotonic snapshot evidence, backup timestamp and restart ledger. It must validate the original volume, exclusive writer, root permissions, image inventory and effective limits. No VM API keys.

Future enrollment must place trusted chain.pem, key.pem, staff-ca.pem and mfa.key in /etc/autoforge-a2 under root control. Use the [owner key procedure](OWNER.md) solely for key formats, assign UID 10001 read access to specific files, keep the staff CA signing key offline and issue personal client certificates. Generate a distinct random 32-byte hex backup.key once on trusted equipment, hold an independent protected copy outside the cloud and never put it in a package or command argument. Initialize a private register using growth.operator init with GROWTH_REGISTER=/register/register.sqlite in the isolated growth volume and enroll the owner with owner.py setup and MFA while paused. Never install provider files. The nine USD offers, original consent rules and existing holds remain. Paystack, NGN, conversion, Bachs and ComitPay execution remain unavailable. Alternatives require verified specifications, eligibility, fees, security and new approval.

For review, the persistent timer requests one serialized pulse at boot and every 30 seconds. Containers have no independent restart. The supervisor rechecks the machine, clock, revision, account, funding, independent power gate, mount and headroom. It permits at most three recovery starts per rolling hour. Host snapshots expire after 150 seconds. Intake and worker gates check the read-only snapshot inside the application. A missing supervisor cannot itself power off a VM. systemd timeouts, unavailable disks and a hung daemon are reasons to insist on a separately armed STOP.

The private dashboard uses the staff mTLS listener, owner session and MFA. Hosting and trial credits shows WAT estimates, health, backup, recovery, power and owner stop. Customer access remains separate. Use only private tunnels with a valid trusted hostname. For an enrolled deployment, inspect without starting anything in Ubuntu.

```bash
sudo systemctl status autoforge-a2.timer autoforge-a2.service --no-pager
sudo journalctl -u autoforge-a2.service -n 60 --no-pager
sudo python3 -B -m checks.a2 inspect
sudo cat /var/lib/autoforge-a2/status/status.json
docker ps --filter label=com.docker.compose.project=autoforge-a2
docker stats --no-stream
```

Missing status on a staged host is expected. Configure the existing checks/monitor.py only on an authorized independent private monitor with its own mTLS client identity. Verify staff /monitor, backup freshness, status age, systemd failures and the external deadline. Docker logs rotate at 5 MB × 3 per service. Bound journald and inspect disk trends. No external alert channel is active.

Private mode runs no campaigns. Pre-launch invokes growth.engine offline only, with a separate SQLite register, loopback-only network namespace and no ledger, channel credentials or sender. It retains approved editorial schedules, duplicate suppression and withdrawal checks. Pending approvals remain off. Missing register, missed health or failed scheduling halts supervised operation. Fixture screening and local drafting supply no evidence of customers, traffic or revenue.

## 7 · Emergency, recovery and migration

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
test "$REGION" = eu-frankfurt-1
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

**Migration.** A supervised pulse requests paired backups every 12 hours and again at shutdown. Each vault archive covers the ledger, immutable requirements, job states and artifact bytes. The separate register includes consent and suppressions. The packager combines authenticated ciphertext with the exact Git tree, revision, locks, Dockerfiles, catalogue, units, this checklist and internal SHA-256 manifest. The source itself is readable. No keys, raw databases or runtime images are included. Protect the entire package. Retain a separately authenticated hash. A different mount alone does not prove independence. Verify /mnt/autoforge-recovery is pre-authorized, encrypted, outside the tenancy failure domain and free, and rotate old copies only after proving restoration. Missing mount blocks persistent operation. The standalone backup command below attempts a local package before the transfer.

```bash
cd /opt/autoforge
sudo python3 -B -m checks.a2 backup
sudo ls -l /var/lib/autoforge-a2/packages
```

If a transfer failed, retrieve the verified pair before loss of access. On **Ubuntu**, select a completed UTC stamp and create a private export in the owner's home. Compare the displayed digest independently on the destination.

```bash
read -r -p 'UTC package stamp YYYYMMDDTHHMMSSZ: ' STAMP
[[ "$STAMP" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
mkdir -m 700 "$HOME/$STAMP" || exit 1
sudo install -m 600 -o "$(id -u)" /var/lib/autoforge-a2/packages/"$STAMP".{zip,sha256} "$HOME/$STAMP/"
(cd "$HOME/$STAMP" && sha256sum -c "$STAMP.sha256" && sha256sum "$STAMP.zip")
```

On a **trusted owner Linux machine**, using the already pinned SSH alias and existing encrypted storage, download only the selected pair. Authenticate the hash against the independent record before extraction.

```bash
set -eu
umask 077
read -r -p 'Pinned SSH alias: ' HOST
read -r -p 'UTC package stamp: ' STAMP
[[ "$STAMP" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
mkdir "$STAMP" && cd "$STAMP"
scp -o StrictHostKeyChecking=yes "$HOST:$STAMP/$STAMP.zip" "$HOST:$STAMP/$STAMP.sha256" .
sha256sum -c "$STAMP.sha256"
read -r -p 'Independently recorded SHA-256: ' EXPECTED
test "$(sha256sum "$STAMP.zip" | cut -d' ' -f1)" = "$EXPECTED"
python3 -m zipfile -e "$STAMP.zip" recovered
cd recovered
sha256sum -c MIGRATION.sha256
cat REVISION
```

Restore **offline in a new private directory** using the verified matching worker image, conventional UID 10001 mapping and a separately supplied key readable only by the authorized process. The working directory below is recovered. Ensure encrypted output storage, sufficient scratch space and access to the two mounted files. No active service or original volume is mounted.

```bash
read -r -p 'Absolute offline backup key file path: ' KEY
test -f "$KEY"
sudo install -d -o 10001 -g 10001 -m 700 "$PWD/drill"
sudo install -o 10001 -g 10001 -m 400 "encrypted/$STAMP.afb" "encrypted/$STAMP.growth" "$PWD/drill/"
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m -e BACKUP_KEY_FILE=/key -e PYTHONPATH=/app -e STAMP="$STAMP" \
  --mount "type=bind,src=$KEY,dst=/key,readonly" -v "$PWD/drill:/register" \
  -v "$PWD/drill:/backup" -v "$PWD/checks/register_copy.py:/run/copy.py:ro" \
  autoforge-worker:local sh -ec '
    python vault.py verify "/backup/$STAMP.afb"
    python vault.py restore "/backup/$STAMP.afb" /register/recovered.db
    python /run/copy.py restore "$STAMP.growth"'
```

- [ ] Check source SHA against reviewed GitHub history. Rebuild matching native images if absent. Existing AMD64 offline images are specific to their original release and cannot run as native ARM64. Initial rebuilds require network access unless matching image archives were already independently saved and verified.
- [ ] Confirm paused restoration, disabled accounts and grants, order, payment, requirement and artifact counts, job leases, disabled campaigns, cancelled drafts and preservation of withdrawals. Restore failures require the previous verified pair. Retain originals.
- [ ] Before any cutover, fence the old writer permanently. Confirm latch, timers, other projects, cloud STOPPED and no automatic start. Record the old and new machine identity, last payment and package digest in an owner-held exclusive cutover register. Do not clone machine IDs, history or permits. Local locks cannot fence a second host. If the original cannot be fenced keep the destination paused.
- [ ] Recheck eligibility, reviews and funding separately for A1, another approved OCI target, AWS trial or compatible Linux. Restore to a new volume only with separate authorization, rotate access, re-enroll MFA, verify all nine synthetic offers and reconcile unsettled work before any intake. Rollback also requires fencing the current writer and reconciling intervening changes, never two writers or silent replay.
