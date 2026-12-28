# Owner checklist · existing AutoForge A2

**Today, review billing and the two schedules. Leave the application disabled.** Work down this list once. Stop at any unverified gate. Do not enter credentials, OCIDs, console exports or private billing details in chat or Git. This workflow assumes the existing root-owned stage at /opt/autoforge. No runtime needs ChatGPT, Codex, GitHub Actions or an owner's laptop.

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
git merge-base --is-ancestor 1105e5e73f25a8b2850d285d8cd76352a1dca55a "$REV"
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
