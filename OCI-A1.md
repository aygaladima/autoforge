# AutoForge Phase 8 | Private OCI A1 installation

The RC1 AMD64 archive stays unchanged. This branch adds a native Linux ARM64 build for a dedicated host. No laptop, OpenAI service, GitHub runner or interactive session is needed after installation. Keep the host powered and patched. A single free VM is a single point of failure. Capacity shortages, idle reclamation and outages can interrupt service. Never generate artificial load to prevent reclamation.

## 1. Owner approval before creating anything

1. Sign in through [Oracle Cloud](https://www.oracle.com/cloud/free/) or register a personal Free Tier tenancy with accurate country and identity details. Choose the home region carefully. Enable MFA and keep recovery codes offline. Stop if card verification would cause an unacceptable hold, if paid terms are required or if the account needs an upgrade. Never share account credentials or keys in chat.
2. Read the [current Always Free terms](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) and [service limits](https://docs.oracle.com/en-us/iaas/Content/General/Concepts/servicelimits.htm). Document access was blocked during development. No tenancy, region, pricing or available capacity has been verified. Treat 2 OCPUs, 12 GB and a 50 GB boot volume as a proposed ceiling only.
3. In Governance & Administration → Limits, Quotas and Usage select the home region and check Compute A1 cores, memory and Block Volume usage across all compartments. Check the actual remaining Always Free monthly allowances separately from service limits. A 31-day month at this size consumes 1,488 OCPU-hours and 8,928 GB-hours. Include existing use, boot volumes, performance units, snapshots, public addresses, data transfer, logging and backup storage. Confirm availability in the selected availability domain. If anything exceeds the free allowance or is uncertain, stop. Retry later if capacity is unavailable.
4. Use an isolated compartment and least-privilege administrative group. Restrict creation privileges and configure tenancy quotas to leave no room for extra compute or volumes where supported. Set free usage notifications and review Cost Analysis daily. Budget alerts cannot cap charges. No trial-only credit, paid image, load balancer, NAT gateway, autoscaling, managed database, paid storage or paid monitoring. No OCI keys or provisioning rights belong on the VM. Host limits cannot enforce Oracle billing.
5. Only after authorization, select Compute → Instances → Create instance. Choose an eligible Ubuntu 24.04 LTS ARM64 platform image, VM.Standard.A1.Flex, 2 OCPUs, 12 GB RAM and 50 GB encrypted boot disk at eligible default performance. Disable optional backup policies and paid add-ons. Use an existing protected VCN and approved private administration route. Permit SSH only from the owner's trusted route and address. Deny inbound web, database, Docker and administration ports in both NSGs and security lists, including IPv6. Allow only required DNS, clock and HTTPS package access via an existing free route. Use an Ed25519 SSH public key. Confirm every item is Always Free eligible and estimated recurring charges are zero before creating. Do not proceed without a working private access and recovery plan.
6. Keep the boot volume persistent. Plan independent encrypted storage outside this host. A second existing Linux host or NAS, power, connectivity, domain, certificate management, outbound traffic and provider fees can have costs. If there is no independently available zero-cost option, leave the relevant gate open. Do not purchase one.

### Read-only account check

In the OCI Console select your home region and open Cloud Shell. Upload the reviewed [oci_review.py](checks/oci_review.py) file and run `python3 oci_review.py` from its directory. It uses the existing OCI CLI session and OCI_REGION and OCI_TENANCY environment variables. If either is missing set it locally from your account settings. Do not send account IDs, passwords, SSH keys or codes. Share only the summary. Domain indices are in CLI list order. A listed shape and available service quota do not prove free entitlement or physical capacity. Unknown values require manual verification. This command cannot create anything or approve a budget.

## 2. Prepare the approved machine

Use a dedicated system with rootful Docker without UID remapping. Keep UID 10001 reserved. Confirm SSH fingerprint from a trusted source before login. Disable password and root SSH login after testing a second key session. Keep the firewall enabled and apply security updates. The following commands assume Ubuntu, network access to trusted registries and an approved commit from PR #19. Replace APPROVED_SHA with the full reviewed SHA.

```sh
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 git python3 python3-venv openssl ca-certificates
sudo systemctl enable --now docker
sudo git clone https://github.com/aygaladima/autoforge.git /opt/autoforge
cd /opt/autoforge
sudo git checkout --detach APPROVED_SHA
sudo git status --short
uname -m
sudo docker compose version
sudo bash checks/arm64.sh
sudo bash checks/qualify-a1.sh
sudo systemd-analyze verify deploy/a1/*.service deploy/a1/*.timer
sudo bash deploy/a1/install.sh
```

Expect aarch64 and an empty Git status. Stop on any error. Use a supported patched Docker Engine (28 or newer for loopback isolation) and Compose v2. If distribution packages are older use [Docker's Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/) before starting. Avoid a second Docker installation. Keep the tree root-owned. The build downloads pinned multiarch bases, hash-checked Python wheels, Debian packages, LibreOffice and PDF tools. It runs synthetic checks and pulls the pinned nginx image. Cold builds require internet or approved mirrors. Do not replace running :local images. Retain the exact validated native images on secure independent storage using docker image save, record image IDs and SHA-256, and load them on matching architecture only. Confirm the pinned edge digest resolves locally before relying on disconnected startup. RC1's [offline AMD64 instructions](OFFLINE.md) apply only to its original archive.

The installer is one-time and leaves the stack disabled. Protect /etc/autoforge/backup.key and mfa.key separately in independent offline escrow. Never regenerate them during migration. Supply trusted chain.pem, key.pem and staff-ca.pem in /etc/autoforge following [OWNER.md](OWNER.md) section 2. Set those three files to owner 10001 and mode 0400, parent root mode 0700. Keep the staff CA signing key and each client key off the VM. No payment secrets or provider overlays. Verify private hostname, expiry, revocation and renewal. Replace certificates and recreate edge on rotation.

## 3. Modes and operation

Edit /etc/autoforge/policy.json with sudoedit. Keep the cost fields fixed. Only after confirming the account in section 1, set always_free_confirmed to true and checked to today's UTC date in YYYY-MM-DD. Review every 30 days. Expired evidence or invalid policy stops the stack on the next supervised check. This is an operator attestation. It cannot detect billing drift.

|Mode|Effect|
|---|---|
|disabled|Stop services. Default. Recovery is available.|
|private|Loopback storefront and staff interface, one worker, no acquisition runs.|
|pre-launch|Same private stack. Allows reviewed local draft generation only with drafts true, approved register and timer.|
|commercial|Rejected. Requires a new reviewed release and owner approval.|

After selecting private, for a **new empty installation only** run the following. Existing or migrated data must skip init.

```sh
cd /opt/autoforge
sudo python3 checks/a1.py init
sudo systemctl enable --now autoforge.service autoforge-health.timer
sudo env FORGE_SECRETS=/etc/autoforge docker compose -p autoforge-a1 -f compose.private.yaml -f deploy/a1.yaml exec api python owner.py setup
sudo python3 checks/a1.py status
sudo python3 checks/a1.py health
```

Use [owner setup](OWNER.md) section 4 for passwords, MFA, intake limits and offers. Keep intake paused initially. Systemd starts the stack at boot. Docker retries failed containers up to five times. The local five-minute timer checks health and reports failure via journal. Unhealthy containers require investigation. Use sudo systemctl stop, start or restart followed by autoforge.service. On an incident issue `sudo python3 checks/a1.py pause`, set disabled, stop timers and stop the service. Protect logs and reconcile before resuming. Confirm after a supervised reboot that health succeeds and a synthetic order survives. Review failed units with `systemctl --failed` and `journalctl -u 'autoforge*'`.

The customer edge listens only on 127.0.0.1:8443. Staff use 127.0.0.1:9443 with mandatory client certificates and account MFA. Use an SSH tunnel over the approved route, for example `ssh -N -L 127.0.0.1:8443:127.0.0.1:8443 -L 127.0.0.1:9443:127.0.0.1:9443 ubuntu@PRIVATE_HOST`. Resolve the trusted certificate hostname locally to loopback and import the personal client certificate only in the staff profile. Never forward 9443 publicly. Future customer publication requires a separately approved customer-only listener mapping TCP 443 to edge 8443, validated public DNS and chain, client IP and rate-limit tests, and renewed isolation testing. The current edge allows listed customer routes only, five requests per second with burst 15, TLS 1.2/1.3 and 64 KiB bodies. No public mapping is installed.

## 4. Timers, monitoring and recovery

Worker CPU cap is 1.1, API 0.55 and edge 0.15. The optional draft container gets 0.2 and 384 MiB, no network or order volume. Shared limits do not reserve capacity for builds, the OS or maintenance. Schedule builds outside service hours. Monitor disk, memory and CPU. Keep the existing daily intake limit conservative. The acquisition worker runs Agent 3's Lagos calendar and checks approvals and suppression on every run. No sending or publication. On a new synthetic register only, initialize once.

```sh
sudo python3 checks/a1.py init-growth
sudo docker run --rm -it --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,size=32m --mount type=bind,src=/var/lib/autoforge/growth,dst=/register -e GROWTH_REGISTER=/register/register.sqlite autoforge-sandbox:local python -m growth.operator dashboard
```

On upgrades first stop the previous scheduler and back up the register. init-growth also upgrades a legacy register in place. Use [growth/PHASE8.md](growth/PHASE8.md) for dashboard commands. Keep channels and publication disabled. Do not install the standalone user timers on this host. After scheduling approval select pre-launch and drafts true, then run `sudo systemctl enable --now autoforge-drafts.timer` and `sudo systemctl start autoforge-task@drafts.service`. The timer checks every five minutes. The health check requires a pulse within 15 minutes. The host pause command also stops campaigns if a register exists. Renew each approval explicitly after recovery. Preserve the independent contact encryption key if future intake is approved.

Before acceptance run `sudo bash checks/qualify-a1.sh` while idle. This disposable check exercises acquisition, encrypted recovery and 30 orders spanning nine offers. Retain its output and the Git SHA. Then check `systemctl list-timers 'autoforge*'`, `sudo python3 checks/a1.py health` and backup integrity before and after an approved reboot. Record the boot IDs from `cat /proc/sys/kernel/random/boot_id` and confirm they differ. Verify timer runs and service logs across boots without a laptop connection. Repeat recovery on another authorized host. CI cannot certify this step.

Use [OPERATIONS-RC1.md](OPERATIONS-RC1.md) for the separate trusted monitor and probe timer. Connect via an authenticated private tunnel ending at localhost:9443, resolving the certificate hostname appropriately. Configure the backup check against the newest independently copied .afb via a maintained regular file. Test missed heartbeats, expired certificates, backup age, low disk, payment holds, pause and receiver acknowledgement. An external host, independent route and approved alert receiver remain required. No external notifications are enabled.

1. Have an administrator mount a separate trusted encrypted recovery filesystem over a protected connection at /mnt/autoforge-recovery. Confirm with findmnt that it survives loss of this VM and permits private exclusive writes. Do not rely on another directory on the boot disk. Maintain offline or immutable generations inaccessible to the VM.
2. Run `sudo python3 checks/a1.py backup`. Check the .afb in /var/lib/autoforge/backups and the remote copy. If a register exists also confirm the matching .growth. Both use authenticated encryption. The databases are individually consistent, not a shared atomic snapshot. Review both before declaring success. With approval use `sudo systemctl enable --now autoforge-backup.timer` for daily copies. Check daily for failures. Rotate verified generations manually before 14 .afb files or 2 GiB remaining on either filesystem. No automated deletion. Increase reviewed tmpfs limits or migrate before snapshots exceed the current 256 MiB temporary workspace.
3. For migration stop source drafts, pause intake, drain jobs and take a final verified backup. Stop the old stack and prevent restart. On a fresh prepared host leave policy disabled. Restore the original escrowed keys securely, preserving permissions. Stage verified archives under /var/lib/autoforge/backups owned by UID 10001 mode 0600. Run `sudo python3 checks/a1.py restore --archive NAME.afb` then `sudo python3 checks/a1.py restore-growth --archive NAME.growth` if applicable. Use actual filenames. Never initialize over lost consent records. Recovered grants, accounts and campaign approvals are disabled.
4. Follow [RECOVERY.md](RECOVERY.md) for identity revalidation. On A1 prefix direct recovery calls with `sudo env FORGE_SECRETS=/etc/autoforge docker compose -p autoforge-a1 -f compose.private.yaml -f deploy/a1.yaml -f deploy/recovered.yaml` then `run --rm --no-deps api python access.py recover OWNER_LOGIN`. The host helper remembers the recovered database. Select private and start the service. Reconcile counts, hashes, post-snapshot receipts, disputes, withdrawals and jobs before resuming. Never operate two writers. Roll back only with a matched previous release, architecture, keys and pre-upgrade copy. Preserve damaged data for investigation.

## Release boundary

Use [ACCEPTANCE.md](ACCEPTANCE.md) for all commercial decisions. Paystack USD stays locked. No Bachs protocol, endpoint or credentials are assumed. The reserved adapter rejects every request pending authoritative documentation and approval. NGN and currency conversion remain off. Native CI is a disposable ARM64 Linux check. It does not prove OCI eligibility, unattended uptime, a successful host migration, external monitoring or a particular availability level.
