# AutoForge owner guide

**RC1 offline installations** — follow [OFFLINE.md](OFFLINE.md) for image import and restore. Set AUTOFORGE_OFFLINE=1 in each shell and insert `-f deploy/offline.yaml` after `-f compose.private.yaml` in direct Compose commands. Skip the source rebuild when using the verified images.

See [commercial operations](growth/PHASE7.md) for the nine offers, acquisition controls and dashboard.

**Release candidate for private use with synthetic data.** No public sales, live cards, outbound campaigns or recurring cloud tasks are enabled. No ChatGPT account is needed to run the software. The steps below use an existing computer. Stop if any step would require a purchase.

See [START-HERE.md](START-HERE.md) for Windows 11, Linux and the lifecycle commands.

For the bundled runtime use [OFFLINE.md](OFFLINE.md) to replace the network build and select the versioned images. The commands below with :local tags describe a source build.

## 1. Choose the right machine

Use a private Linux x86-64 computer with Python 3.12, Docker Engine, Docker Compose v2, synchronized time, encrypted storage and room for a database plus two backup copies. Ask a trusted administrator for help with Linux permissions and certificates if needed. A Docker administrator can read application data. Restrict that role.

Copy or extract the reviewed source into a private folder. Open a terminal inside it. Keep one shell open for the following steps. Confirm Docker is working.

```sh
docker version
docker compose version
docker info
```

Confirm that Linux resource controls work. A warning about unsupported CPU, memory or process limits blocks production acceptance. The private profile uses two local ports. Do not open firewall ports or configure router forwarding.

## 2. Prepare keys outside the project

Use a protected directory on encrypted storage. Set FORGE_SECRETS to its absolute path in each new terminal. The sample below creates an empty directory. If it already exists, check what is there before proceeding. Never overwrite an existing key.

```sh
umask 077
export FORGE_SECRETS="$HOME/autoforge-private"
mkdir -m 700 "$FORGE_SECRETS"
python3 -c 'import os,base64,secrets; open(os.path.join(os.environ["FORGE_SECRETS"],"mfa.key"),"xb").write(base64.urlsafe_b64encode(secrets.token_bytes(32)))'
```

Have your trusted administrator supply these files in that directory.

|File|Purpose|
|---|---|
|chain.pem|Trusted HTTPS certificate chain for the private hostname|
|key.pem|Matching private server key|
|staff-ca.pem|Authority that issued staff client certificates|
|mfa.key|Key created above for encrypting authenticator seeds|

Use an individual client certificate in each staff browser. Keep the issuing authority's signing key off the host. Map the private hostname to loopback on the server or use a separately approved private connection. Do not override browser certificate warnings. Grant mapped container UID 10001 read access to the required files using restricted permissions or ACLs. Rootless Docker may map it to a different host UID. Do not make keys public or commit them.

Keep a separate backup key in a protected location, with a secure independent recovery copy. Generate once with the following command after choosing a new file path. Do not use this path for the MFA key.

```sh
export BACKUP_KEY_FILE="$HOME/autoforge-backup-key"
python3 -c 'import os,secrets; open(os.environ["BACKUP_KEY_FILE"],"x").write(secrets.token_hex(32))'
```

Loss of the backup key makes the encrypted archive unusable. The database volume itself still needs host encryption.

Prepare the backup directory before using the lifecycle commands. On Linux with conventional Docker and no user remapping, the following is an example using the acl utilities. Check the host UID mapping first. Substitute the correct mapped account on rootless systems. Do not apply these commands to unrelated files. Restrict the containing directories to the owner.

```sh
export BACKUPS="$HOME/autoforge-backups"
mkdir -m 700 "$BACKUPS"
setfacl -m u:10001:r "$FORGE_SECRETS"/{chain.pem,key.pem,staff-ca.pem,mfa.key} "$BACKUP_KEY_FILE"
setfacl -m u:10001:rwx "$BACKUPS"
```

## 3. Build and start the private profile

Use the same source for both builds. Building from source requires package registry access. The supplied runtime images do not. Add the BuildKit CA option described in [the technical guide](RELEASE.md) only when your network requires it. Never disable certificate checks.

```sh
chmod 644 deploy/nginx.conf
docker build -t autoforge-sandbox:local .
docker build -f Dockerfile.worker -t autoforge-worker:local .
docker compose -f compose.private.yaml config --quiet
python3 checks/preflight.py
```

Stop if the check reports an error. It compares the application files in both local images to the source, checks loopback ports, confirms the isolated worker and checks for disabled payment configuration in the base private file. It runs disposable containers offline with no host mounts and uses a placeholder secret path. Record both image IDs. It does not validate the keys, underlying operating system, existing containers or alternate Compose overrides. Use a clean, trusted release directory. If the images differ, build the API first and then the worker again from that directory. Start only after a successful check.

```sh
docker compose -f compose.private.yaml up -d --wait
docker compose -f compose.private.yaml ps
```

Expect healthy edge, API and worker services. The API image name contains sandbox for compatibility. The private file starts it in private mode. Always include `-f compose.private.yaml`. Plain `docker compose up` starts a different demo. Never share their volumes.

## 4. Run the owner setup

```sh
docker compose -f compose.private.yaml exec api python owner.py setup
```

1. Expect **no configured payment currencies** on first installation. Stop if a payment setting is unexpected.
2. Choose a unique login and long password. Create a new random Base32 authenticator secret of at least 32 characters in a trusted password manager. Add it manually to your authenticator as a time-based six-digit code with a 30-second period. Enter the same secret and current code in the hidden prompts. Save recovery material securely. Never paste it into chat.
3. Choose a daily intake cap. Type YES only for offers approved for private testing. Press Enter to leave automatic delivery off. The first setup closes intake before enrollment and finishes paused. If interrupted, rerun setup and verify all settings.
4. Visit the private hostname on port 9443 at /admin using your staff certificate. Sign in with the next authenticator code. Review the queue and automatic delivery settings. Independently confirm the emergency procedure below. Resume only when ready for private tests.
5. Create a customer login for a verified test user. Use a different password and a separate browser profile.

```sh
docker compose -f compose.private.yaml exec api python access.py customer buyer1
```

Customers use the private hostname on port 8443 at /. Select a template and file type, enter synthetic information and confirm once. Refresh My orders after an interruption. A pending order with checkout disabled is expected. The customer site cannot simulate payment. Run the disposable verification below for a complete rehearsal.

## 5. Keep payment and publication off

The nine prices are in [the USD catalogue](growth/PHASE7.md). The five new ZIP offers stay hidden until individually approved. Paystack is the selected processor. Merchant review is pending. Leave all payment overlays off. The private profile refuses NGN configuration and never converts prices. Do not request, store or use a live key. See [merchant checks and test-only overlays](RELEASE.md#nigerian-merchant-and-pricing-gates) only after separate authorization. Rerunning setup changes the intake and automation settings and pauses operations. It never enables a provider.

## 6. Daily checks and emergencies

```sh
docker compose -f compose.private.yaml ps
docker compose -f compose.private.yaml exec api python owner.py status
```

Review jobs, provider exceptions, urgent tickets and denied access in the staff dashboard. For automatic delivery, each offer needs owner approval and independent verification of a matching test receipt. A retry, dispute or security hold requires human review. Never send grants through a URL. Verify the buyer privately before reopening an interrupted delivery.

For an emergency, use this host command. It pauses intake, revokes sessions and outstanding grants, and clears automatic approvals.

```sh
docker compose -f compose.private.yaml exec api python owner.py pause
docker compose -f compose.private.yaml stop
```

If the API is down, stop the project immediately. Run the pause command with `run --rm --no-deps api python owner.py pause` in place of `exec api python owner.py pause` before restarting. Preserve the volume. Do not use `down -v` on persistent installations. Review receipts, logs and affected accounts, rotate compromised secrets and resume only after independent review.

## 7. Monitor and rehearse recovery

On a separate trusted computer, use Python 3 and a dedicated client certificate. Run the following from the source folder, replacing the example hostname and file paths. Use a private route approved by the owner. The listener is loopback-only by default.

```sh
python3 checks/monitor.py --host PRIVATE_HOST --ca /secure/server-ca.pem --cert /secure/monitor.pem --key /secure/monitor.key
```

Exit 0 means healthy, 1 means a reported problem or intentional pause, and 2 means the probe failed. It checks worker heartbeat, failed jobs, overdue retries, expired claims, urgent tickets, repeated denials, free space, pause state and provider exceptions. A positive payment_review count means staff should inspect Payment review in the dashboard. A test_window_closed alert means an installed test overlay lacks valid approval. Remove that overlay and keep payments off. Optional `--backup PATH --max-age 86400` checks the specific file you name for a recent timestamp, minimum length and the expected archive header. Supply a regular file, never a symbolic link. Keep the recovery key away from the monitor. Run the offline verification in RECOVERY.md for each new backup. Configure your existing monitor to alert on nonzero exits and missing probes only after authorization. No alert account, external receiver or schedule was created.

Follow [backup and rollback](RECOVERY.md) before any upgrade. Run disposable drills on a separate machine or with the persistent project stopped. See [release gates](ACCEPTANCE.md) before making any commercial decision.

## 8. Run an offline business rehearsal

Run this from the reviewed source directory after building the matching worker image. It uses a disposable database, synthetic identities, a fake provider and a temporary campaign register. No private installation, credentials, network, customer list or ChatGPT session is needed.

```sh
docker run --rm -i --pull=never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m -e PYTHONPATH=/app \
  autoforge-worker:local python - < checks/rehearse.py
```

Allow several minutes for document conversion. Expect synthetic to be true, sends to be zero, nine guide checks, nine deliveries and support_escalated to be true. Each guide must honor consent, avoid duplicates and cancel on withdrawal. Each order uses a signed synthetic payment, checks replay, starts a new worker process and attempts customer-only delivery. The support check advances the maintenance clock in the disposable database. An error or missing result blocks acceptance. Keep the real checkout closed even after a successful rehearsal.

Store the reviewed source ZIP, product originals and checksum files on separate encrypted media. Check each with `sha256sum -c FILE.sha256` in the directory containing the matching ZIP. The source and example products do not contain your live database or recovery keys. Follow RECOVERY.md for those.
