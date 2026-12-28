# Owner checklist · existing AutoForge A2

**Today, review billing and the two schedules. Leave the application disabled.** Work down this list once. Stop at any unverified gate. Do not enter credentials, OCIDs, console exports or private billing details in chat or Git. This workflow assumes the existing root-owned stage at /opt/autoforge. No runtime needs ChatGPT, Codex, GitHub Actions or an owner's laptop.

## Serverless trial · owner procedure

**Current state is disabled.** These steps require separate owner approval before account changes, private operation, OAuth consent, upload or exposing even the signed heartbeat endpoint. No customer-facing site, payment processor, external acquisition or cloud power API is enabled here. Do not add a second VM, billing subscription, domain or certificate purchase. The original strict Linux route below remains available separately. Never mix modes, switch an enrolled host or erase a latch.

### 1. Verify the existing resources

* In Frankfurt, confirm the original autoforge-production instance ID, AD-1, Ubuntu ARM64 A2 Flex, one OCPU, 8 GB and the original 50 GB disk. In Cloud Shell run `bash deploy/a2/inspect.sh` from the approved source with the instance ID and **all** authorized compartments including root. Verify visibility across the tenancy. Keep the private instance.json and all list-*.json together in a new encrypted directory. Repeat at each renewal. Check the console for changes, IAM authority to execute, hidden filters, unrelated automations and recent failures. Keep one active static one-time autoforge-trial-safety-stop STOP_RESOURCE at **2027-01-01 00:00 UTC (01:00 Lagos)**. If duplicates exist compare exact target, time, state and execution authority, obtain specific approval for any deactivation, preserve the verified STOP, then export again. Never grant INSTANCE_POWER_ACTIONS to the host or Worker.
* Check [Oracle Free Tier](https://www.oracle.com/cloud/free/faq/) and your actual subscription and card terms. Require explicit confirmation that it is unupgraded, has no chargeable commitments or automatic paid transition and cannot charge the card during this trial. Verify the exact UTC expiry, new balance, all pending usage and EUR rates per [funding worksheet](ORACLE-FUNDING.md). The displayed January 24 date alone is insufficient. If anything is unknown, stay disabled and independently check the existing VM costs now. Stopping AutoForge does not stop OCI billing.
* Confirm Workers **Free** and D1 Free, account-wide headroom, Cron availability and no paid fallback. Check Google storage management and subscriptions for the permanent no-cost allocation after any promotions or sharing end. Count Gmail, Photos, trash and other usage. Do not rely on the displayed 400 GB. Confirm Drive API quota, organizational restrictions, eligible OAuth publishing status and no billing requirement. Never enable paid capacity. Retain an offline independent copy and MFA recovery methods.
* Follow **Verify identity before SSH**, **Ubuntu · safe update** and **Ubuntu · qualification and private inputs** below on the existing disabled host after review and merge. Use the new guard.pub from step 2, keep existing secrets, skip Linux-specific guard/mount instructions, and leave the original funding.json untouched. Do not initialize until step 5. Work outside the Git checkout for all account exports, tools, receipts and private files.

### 2. Bind three independent keys and prepare Cloudflare

Use an encrypted private directory, Bash, OpenSSL 3, Python 3.12 and Node 24 on a trusted owner workstation. Set REPO to the absolute reviewed checkout. Use fresh filenames only. Keep owner.key offline between approvals. In a **new empty** key directory run

```bash
umask 077
for role in owner guard; do
  test ! -e "$role.key" || exit 1
  openssl genpkey -algorithm ED25519 -out "$role.key"
  openssl pkey -in "$role.key" -pubout -out "$role.pub"
done
```

Only on the A2 as root, in /etc/autoforge-a2, run once

```bash
umask 077
test ! -e host.key && openssl genpkey -algorithm ED25519 -out host.key
openssl pkey -in host.key -pubout -out host.pub
```

Use pinned SSH to copy only host.pub back and owner.pub and guard.pub to A2. Verify public key fingerprints independently. On A2 keep host.key, owner.pub, guard.pub and both new JSON configuration files root-owned mode 600. No private owner key on A2 and no Oracle or Drive credentials in Cloudflare.

Copy the guardian folder **outside Git**. In that copy run

```bash
export WRANGLER_SEND_METRICS=false
npm ci --ignore-scripts --no-audit --no-fund
npm test
npx --no-install wrangler deploy --dry-run
```

Only after authorization use Wrangler login with the Free account. Run `npx --no-install wrangler d1 create autoforge-guardian` once. Replace only the zero UUID in the private wrangler.toml with the returned ID. Check that there is exactly one DB binding. Run `npx --no-install wrangler d1 migrations apply autoforge-guardian --remote`, then `npx --no-install wrangler deploy` with workers_dev and preview_urls still false. In Workers & Pages select this Worker → Settings → Variables and Secrets. Configure HOST from step 4 and HOST_PUBLIC and OWNER_PUBLIC from the following public-key encoding, one value per key

```bash
for key in host.pub owner.pub; do
  openssl pkey -pubin -in "$key" -outform DER | tail -c 32 | openssl base64 -A
  echo
done
```

For SIGNING_KEY use an encrypted Worker secret. From the private Wrangler directory with KEYDIR set to the absolute owner key directory, pipe the PKCS8 bytes directly

```bash
openssl pkcs8 -topk8 -nocrypt -in "$KEYDIR/guard.key" -outform DER |
  openssl base64 -A | npx --no-install wrangler secret put SIGNING_KEY
```

Verify the one-minute trigger and D1 cron value before enrollment. **Only after separate endpoint authorization**, enable the workers.dev route in Settings → Domains & Routes for this Worker alone. Preserve bindings during future changes. No custom domain, no public application ports. Set /etc/autoforge-a2/guardian.json to `{"hostname":"autoforge-trial-guardian.YOUR-SUBDOMAIN.workers.dev"}` using the real lowercase name. Only signed POST /pulse is accepted. Anonymous requests can still exhaust quota. Missing routing, bad secrets or exhausted quota block permits.

### 3. Connect Drive privately and drill recovery

In a zero-cost Google Cloud project without paid billing, enable Google Drive API. Configure Google Auth Platform → Branding and Audience for your account. Under Data Access request **only** https://www.googleapis.com/auth/drive.file. Create an OAuth Desktop client and download its JSON into the protected workstation folder. Confirm offline access and consent longevity. External Testing refresh tokens can expire in seven days. Do not rely on Testing for persistent operation. Complete any required verification, check revocation, organization policy and time-limited access. If publishing requires new authorization or expense, stop.

On the trusted workstation in the repository with its matching Python dependencies, use absolute private paths and a verified **total** byte cap no higher than 10737418240. This includes existing use. Run

```bash
python3 -B -m checks.drive_consent "$CLIENT_JSON" "$PRIVATE/drive.json" "$FREE_BYTES"
```

The browser must be local. Review the account and single scope. The tool uses a random loopback port, state and PKCE, checks token refresh and quota and writes a new private file. Transfer drive.json over pinned SSH to /etc/autoforge-a2 with mode 600. Escrow backup.key separately from credentials and encrypted archives. Avoid terminal logs. On A2 as root from /opt/autoforge run

```bash
PY=/var/lib/autoforge-a2/qualification/venv/bin/python
"$PY" -B -m checks.drive check
```

Before attesting to independent restore, do an authorized synthetic upload and recovery on separate owner equipment using the same app, isolated test paths and disposable data. On trusted Linux equipment with a clean, reviewed Git checkout, installed project dependencies and protected /etc/autoforge-a2/drive.json, run `python3 -B -m checks.drive drill AUTHORIZED-SYNTHETIC-COPY` as its authorized root operator. This explicitly uploads one encrypted synthetic package with a disposable key. Confirm the restored ledger and withdrawal, record the evidence and review only that named test file for manual cleanup. Verify new credentials again after access-token expiry. Stop on unexpected API quota, storage, scope, redirect or retention behavior. No automatic deletion or token replacement.

### 4. Sign genuine funding evidence and renew before it expires

In a fresh private workstation folder EVIDENCE place the current Cloud Shell exports, completed funding.json, rates.json and approval.json based on deploy/a2 templates. Use the full merged main revision, target and one retained schedule OCID. Keep the standard approval ENROLL PRIVATE A2 and honest acceptance flags. Leave stop_drill false for this route. Add guardian set to serverless, trial_approval set to the exact phrase **ACCEPT NO GUARANTEED EARLY OCI STOP** and only after verification set unupgraded, terms_verified, cloudflare_free, drive_free, all_compartments and no_other_automation to true. Require verified reboot, independent restore and TLS as before. Choose private or pre-launch for offline scheduling only. EUR reserve must be at least 25. Use the real oldest verification timestamp, matching rate evidence, stop_by 2027-01-01T00:00:00Z and independently authorized funding coverage through at least 00:15 UTC for the provider transition. This margin cannot extend runtime.

From the reviewed repository within 15 minutes of evidence time, choose a new output filename and run

```bash
python3 -B -m checks.serverless "$EVIDENCE" "$KEYDIR/owner.key" "$PRIVATE/new-signed.json"
```

Record the printed HOST in Cloudflare. It binds the target, revision and schedule without sending the OCIDs. The owner signature attests manual verification. Oracle does not sign these exports. Transfer approval.json once and each signed bundle privately to root-only staging. From A2 root, set STAGED to the protected incoming file and use

```bash
cd /opt/autoforge
E=/etc/autoforge-a2
install -m 600 "$STAGED" "$E/signed.next"
mv -T "$E/signed.next" "$E/signed.json"
python3 -B -m checks.a2 funding
```

Repeat the entire evidence check and signature **before 20 hours** and after any material change. Keep the workstation clock synchronized. Never redate stale figures. Verified time must advance and credit must decrease within the earlier cost bound. A fresh signature can renew the 24-hour window, never the previous safety ceiling or January 1 STOP. The 30-minute shutdown margin applies even if a later file is supplied. No automatic billing feed or unattended indefinite renewal. Recheck D1 authorization after the next pulse. A missed renewal, stale inventory or uncertainty requires suspension. Do not edit history.

### 5. Enroll, supervise and stop

On the trusted A2 in /opt/autoforge use the preflight, initialize, second preflight, enroll and start commands below in order, **skipping the independent Linux arm step**. Keep the stack paused and have start ready immediately after enroll. Never initialize over existing data. Confirm the uploaded recovery receipt before allowing the first heartbeat to lapse. Verify the private tunnel, staff certificate and MFA, timer, database, delivery and offline scheduler after a supervised restart. Keep the approved USD catalogue, provider lock, NGN lock, marketing lock and manual commercial gates unchanged.

Use the private Cloudflare D1 console to inspect epoch seconds and audit history

```sql
SELECT unixepoch()-seen AS heartbeat_age,unixepoch()-cron AS cron_age,
       unixepoch()-backup AS copy_age,approved,deadline,stopped,reason FROM guard;
SELECT * FROM events ORDER BY id DESC LIMIT 20;
```

Expect a 30-second host timer, a permit of at most 120 seconds, Cron freshness within 240 seconds, heartbeat loss latch at 300 seconds, backup younger than one day and an unexpired funding margin. Reboots must recover within these constraints. A stop or failure latches locally. D1 also suspends on a signed stop, stale heartbeat, backup or funding. For emergency denial in D1 use

```sql
UPDATE guard SET stopped=unixepoch(),reason='owner' WHERE id=1 AND stopped=0;
```

Immediately run `sudo python3 -B -m checks.a2 stop` from /opt/autoforge if reachable. Check journal, shutdown.json, final backup and containers. Failure status for unconfirmed OCI power is expected. A permit expires even if Cron or networking fails. Local draining, an OS shutdown and OCI STOPPED are distinct. This mode **cannot guarantee early cloud shutdown**. Check the Oracle console immediately, arrange an authorized manual STOP if necessary and independently run `python3 -B -m checks.a2_evidence --observe "$ID"` with a read-only OCI client. Record actual observation time and retained storage/network costs separately. Never reset suspended state to resume, require a new reviewed recovery decision.

### 6. Recovery on independent equipment

Every enrollment, 12 hours and shutdown create an encrypted ledger and consent register plus revision, source and migration manifest. The full ZIP gets a separate AES-GCM envelope before transfer. Files are capped at 512 MiB with a spare quota allowance, 2 MiB resumable chunks, three bounded attempts and a 115-second host transfer timeout. Hourly checks compare Drive ID, size, trash state, SHA-256 and quota. The Worker trusts the signed host report, it cannot read Drive. A slow upload can suspend work. Preserve failed session files privately. For a stopped, fenced host retry only the same completed stamp using `"$PY" -B -m checks.drive upload "$STAMP"`. Never run concurrent copies. Keep at least two independently restored generations. Stop routine rotation at 13 packages or 17 ledgers, maximum 14 and 18 respectively. Remove only verified matching owned sets manually after review. Trash can still count toward storage.

Independently save each completed /var/lib/autoforge-a2/packages/STAMP.drive receipt (no session field), original SHA-256 and backup key in separate protected locations. On a trusted isolated recovery machine with matching source and Python dependencies, provide /etc/autoforge-a2/drive.json and backup.key securely. Use a new private output path and a root-only receipt

```bash
"$PY" -B -m checks.drive restore "$RECEIPT" "$PRIVATE/$STAMP.zip"
cd "$PRIVATE"
sha256sum "$STAMP.zip"
mkdir -m 700 recovered
unzip -q "$STAMP.zip" -d recovered
cd recovered
sha256sum -c MIGRATION.sha256
cat REVISION
```

Compare the ZIP hash with the saved original before extraction. If the VM and receipt are lost, use Drive UI to download the private AF-ID.afb and compare its hash with the D1 backup event or escrowed digest. In a fresh encrypted directory with trusted code, authenticate via vault.crypt using the separate 32-byte hex key and decrypt to a temporary path. Discard incomplete output on any error. Verify source independently before executing it. Follow [isolated restore and fencing](ORACLE-RECOVERY.md#export-and-isolated-restoration) from the offline Docker step. Verify paused accounts and grants, all nine offers, ledger and artifacts, suppressed contacts and inactive campaigns. Keep the original writer fenced through migration and rollback. Runtime images require separate verified archives or a rebuild with network access.

### Evidence and operating limits

[Workers limits](https://developers.cloudflare.com/workers/platform/limits/), [D1 limits](https://developers.cloudflare.com/d1/platform/limits/) and [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/) reviewed against the [official docs tree](https://github.com/cloudflare/cloudflare-docs/tree/e48d5f155d93dea4f03a8877590c42ab9f836fd2). One of five Free triggers, 2,880 normal HTTP pulses plus 1,440 scheduled runs per day versus 100,000 requests. A pulse has a 4 KiB input bound and one D1 call, Cron one batch of three statements, no external fetch, versus 50 subrequests. Budget under 30,000 normal daily row writes including indexes and steady-state deletion, well below 100,000 writes and 5 million reads with singleton and age indexes. Seven-day event cleanup deletes up to 100 per tick. No cleanup during Cron outage. Check actual D1 metrics and 500 MB per database, 5 GB aggregate storage. Verify the 10 ms CPU budget for both triggers and 128 MB isolate limit using live analytics and resource errors before relying on it. Local workerd and Wrangler dry runs cannot certify those limits, provider scheduling, latency or SLA. No guarantee of availability.

[Drive API schema](https://github.com/googleapis/google-api-python-client/blob/main/googleapiclient/discovery_cache/documents/drive.v3.json) supports generated IDs, drive.file, quota fields and SHA-256. Recheck [uploads](https://developers.google.com/workspace/drive/api/guides/manage-uploads), [API limits](https://developers.google.com/workspace/drive/api/guides/limits) and [OAuth expiry](https://developers.google.com/identity/protocols/oauth2#expiration) before authorizing. Oracle and Google account terms, exact quotas, refresh longevity and live restoration remain unverified. Provider help pages were inaccessible from the development environment. No service was activated.

## Alternative · strict independent Linux guardian

1. **Oracle console and Cloud Shell.** Check the current balance and every cost in [Funding](ORACLE-FUNDING.md). Run [the read-only inventory](ORACLE-SECURITY.md) first. Keep the scheduled 01:00 Lagos January 1 stop. Resolve duplicates only after independent comparison and explicit approval. Check the availability of an independent Linux guard, a genuinely restricted authority, and existing encrypted recovery storage outside the tenancy. If any is absent use the supervised fallback. Do not purchase anything.
2. **Owner equipment.** Complete independent SSH trust verification below. Authenticate the private HTTPS hostname and staff CA. Hold the backup key separately.
3. **GitHub.** Review the single PR and passing checks. Only merge after review. Copy the complete merged main SHA. Updating the staged source does not authorize launch.
4. **Ubuntu.** Prepare the existing disabled stage, supply verified inputs and qualify the exact native images. No cloud provisioning.
5. **Independent operator.** Verify a separate restore drill, dedicated profiles, actual stop evidence, no extra cost and signed guard identity. No enrollment until all evidence is available.
6. **Ubuntu and independent Linux host.** Only after separate approval, initialize paused, enroll one writer, then start privately. Check both machines. Follow [Recovery](ORACLE-RECOVERY.md) before any migration.

## Verify identity before SSH

From an already trusted, independent OCI serial console session for the exact instance, use the following Ubuntu command. If unavailable, use an independently authenticated provider record. Compare the complete fingerprint with the original pinned client key. Never bypass a mismatch or disable strict checking.

```bash
sudo ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub
```

## Ubuntu · safe update

Run in Bash as the trusted administrator on the existing root-owned checkout. Preserve local changes if any command refuses. No keys or downloads from unreviewed branches.

```bash
sudo -i
set -eu
cd /opt/autoforge
export PYTHONDONTWRITEBYTECODE=1
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain --ignored)"
test "$(git remote get-url origin)" = https://github.com/aygaladima/autoforge.git
read -r -p 'Approved 40-character merged main SHA: ' REV
git fetch origin main
test "$(git rev-parse origin/main)" = "$REV"
git merge-base --is-ancestor 07339fea46269ec4624dae2cc04759dd1493c25c "$REV"
git merge --ff-only "$REV"
bash deploy/a2/control.sh prepare "$REV"
python3 -B -m checks.a2 firewall
```

Inspect the read-only diff of saved and active IPv4 and IPv6 append rules. Different tables and Docker chains may look alike. Preserve SSH, established sessions, metadata, storage and link-local rules. Do not flush, deduplicate or rewrite rules on suspicion. No live duplicate has been independently diagnosed.

Continue in the same root shell. After reconnecting, return to /opt/autoforge, export PYTHONDONTWRITEBYTECODE=1 and enter the independently approved revision again. The prepare command preserves the existing worksheet and only installs missing templates and reviewed inactive units.

## Ubuntu · qualification and private inputs

Verify permission to consume existing credits for the build, network transfers and synthetic tests. Confirm free disk and time margin first. Require Python 3.12 with venv and OpenSSL. The native build needs registry, Debian and PyPI access. It refuses active workloads and unexpected image tags. Preserve any existing images for review. Rerun qualify.sh only for the same interrupted revision. Review the performance receipt and kernel logs.

```bash
bash deploy/a2/qualify.sh "$REV"
cat /var/lib/autoforge-a2/qualification/performance
journalctl -k -b --grep='oom|Out of memory' --no-pager
```

Complete [the funding worksheet](ORACLE-FUNDING.md). Obtain approval for the private hostname, an existing trusted certificate chain and matching key, individual staff client certificates and the staff CA. Never purchase certificates. Keep the CA signing key offline. Use the independently verified guard public key from [Security](ORACLE-SECURITY.md). Use rootful Docker with confirmed UID/GID 10001 and no user remapping. Place chain.pem, key.pem, staff-ca.pem and guard.pub in /etc/autoforge-a2 by authenticated transfer. Preserve existing secrets. Only for a new empty installation with no historical ledger, create missing keys once and immediately escrow separate protected copies outside OCI. Never generate replacement keys for an existing ledger.

```bash
(
  cd /etc/autoforge-a2
  umask 077
  python3 - <<'PY'
from pathlib import Path
import secrets,base64
for name,data in (("backup.key",secrets.token_hex(32).encode()),("mfa.key",base64.urlsafe_b64encode(secrets.token_bytes(32)))):
    if not Path(name).exists():
        with open(name,"xb") as out:
            out.write(data)
PY
  chown root:10001 chain.pem key.pem staff-ca.pem mfa.key backup.key
  chmod 640 chain.pem key.pem staff-ca.pem mfa.key backup.key
  chmod 600 guard.pub funding.json approval.json rates.json
)
sudoedit /etc/autoforge-a2/approval.json
python3 -B -m checks.a2 funding
```

Use the original target and retained schedule OCIDs, approved revision and phrase ENROLL PRIVATE A2. Only confirm verified checks in approval.json. The independent restore check requires evidence on separate equipment, initially with synthetic data. For stop_drill require a separately authorized successful control-plane exercise. If the provider cannot prove narrow authorization, do not mark it complete. Provide a separate, existing encrypted POSIX recovery mount as described in [Recovery](ORACLE-RECOVERY.md).

## Ubuntu · gated initialization

The preflight is diagnostic. It performs temporary read-only image comparisons. Before first initialization only the missing original volume may be expected. Resolve all other errors first. Initialization creates only the dedicated empty volume, starts no persistent listener, and uses the existing interactive password and MFA setup. Keep intake paused. An interrupted setup can resume using the original bound volume. Never delete or adopt an unidentified volume.

```bash
bash deploy/a2/control.sh preflight "$REV"
```

```bash
bash deploy/a2/control.sh initialize "$REV"
bash deploy/a2/control.sh preflight "$REV"
```

## Independent Linux host then Ubuntu · authorized activation only

Complete the [independent arm procedure](ORACLE-SECURITY.md) on the separate host. Have Ubuntu ready to enroll immediately. Arming without a fresh request can stop the instance. Do not run these commands unless both hosts and the operator are ready.

```bash
bash deploy/a2/control.sh enroll "$REV"
bash deploy/a2/control.sh start "$REV"
systemctl status autoforge-a2.timer --no-pager
journalctl -u autoforge-a2.service -n 40 --no-pager
cat /var/lib/autoforge-a2/status/status.json
docker stats --no-stream
```

Enrollment waits up to 100 seconds for a signed permit after creating a verified backup. A repeated enrollment validates the original history without replacing it. An interrupted start needs a new successful verification before proceeding. Check the independent journal and state as well. A timer is never a substitute for healthy containers or a scheduled cloud STOP. Never edit the history, disable safety checks or run Compose up by hand.

**Local equipment.** With the trusted SSH alias and approved private hostname mapped locally to loopback, forward only private ports. Import your personal staff certificate. Visit https://your-approved-private-hostname:9443/admin with a valid certificate and MFA. Private customer access is on 8443. Closing this tunnel does not stop enrolled server processes.

```bash
read -r -p 'Pinned SSH alias: ' HOST
ssh -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -N -L 127.0.0.1:9443:127.0.0.1:9443 -L 127.0.0.1:8443:127.0.0.1:8443 "$HOST"
```

For emergency stop or an expired window use [Security](ORACLE-SECURITY.md). Verify the final independent archive. Never restart the old writer after migration.
