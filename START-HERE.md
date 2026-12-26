# AutoForge v1.0.0-RC1 · owner installation

Use this release only for private preparation. Paystack is under review. Leave every payment overlay off. Public sales, outbound campaigns, provider testing and actual charges have no authorization. Do not publish customer examples. The application, worker and monitoring client run without ChatGPT, Codex or OpenAI accounts.

**Read the release manifest before installing.** The single owner ZIP contains this source directory, a separate folder of synthetic examples, verification evidence and SHA256SUMS. Keep the original ZIP on encrypted storage. Verify the ZIP against the separately supplied SHA-256 before extracting. Run `sha256sum -c SHA256SUMS` from the extracted top directory. Then change into `autoforge`. If any check fails, stop. The archive contains three Linux AMD64 images and hash-locked Python wheels. It excludes owner databases, keys and real customer records. See [offline installation and recovery](OFFLINE.md) for the registry-free route. Use [ACCEPTANCE.md](ACCEPTANCE.md) as the sole activation checklist.

## Windows 11 with Docker Desktop

Use x64 Windows 11 with virtualization enabled and an existing eligible Docker Desktop installation. Check [Docker Desktop terms](https://www.docker.com/pricing/faq/) before proceeding. If your organization needs a paid subscription, stop and use an existing eligible Linux machine. Keep BitLocker enabled. This route is for local evaluation. A sleeping laptop, signed-out user or stopped Docker Desktop interrupts the services.

1. In administrator PowerShell run `wsl --status` and `wsl --list --verbose`. If needed, install with `wsl --install -d Ubuntu-24.04`, restart Windows, open Ubuntu and finish the Linux user setup. Use `wsl --update` and ensure the distribution uses WSL 2. See [Microsoft's instructions](https://learn.microsoft.com/windows/wsl/install).
2. In Docker Desktop use Linux containers, enable the WSL 2 engine and enable Ubuntu integration under Resources → WSL Integration. Apply and restart. Do not enable the unauthenticated Docker TCP API.
3. In PowerShell, from Downloads, run `Get-FileHash .\AutoForge-Release-v1.0.0-RC1.zip -Algorithm SHA256`. Compare the result with the supplied ZIP hash.
4. In Ubuntu use the following commands. Replace WINDOWS_USER with the actual Windows profile folder. Keep files in the Linux home directory to preserve permissions. Avoid cloud-synced or Windows-mounted key directories.

```sh
umask 077
mkdir -m 700 "$HOME/forge-rc1"
cd "$HOME/forge-rc1"
python3 -m zipfile -e "/mnt/c/Users/WINDOWS_USER/Downloads/AutoForge-Release-v1.0.0-RC1.zip" .
sha256sum -c SHA256SUMS
cd autoforge
docker version
docker compose version
```

Run all subsequent shell instructions inside Ubuntu. For offline setup skip network-based installation steps only if Docker Desktop, WSL 2, Ubuntu, Python 3.12 and the trust material are already available. Import your trusted staff client certificate with its private key into the current Windows user's personal certificate store. Trust the verified private issuing CA for the server in the browser. Test localhost forwarding and the certificate hostname. If either fails, stop and check Docker Desktop and WSL settings. Never bypass the TLS warning or expose the ports to the LAN. Windows 11 execution still needs an owner-host trial.

## Linux production server preparation

Use a dedicated, patched Linux x86-64 host with encrypted persistent storage, reliable time, Python 3.12, OpenSSL, Docker Engine and the Compose v2 plugin. Ubuntu 24.04 LTS is a suitable baseline. Follow [Docker's installation guide](https://docs.docker.com/engine/install/ubuntu/) and limit Docker administration to trusted operators. Do not install on a shared or public-facing app stack. Keep ports 8443 and 9443 on loopback. Restrict the server firewall and SSH access. Retain separate tested recovery media and monitor disk space. Allow headroom for both image pairs, build cache, the growing database, temporary conversions and backups. Check `df -h`, `docker system df` and `docker info` before builds. Verify cgroup enforcement. Never prune volumes to solve disk pressure.

In an empty private directory, compare `sha256sum AutoForge-Release-v1.0.0-RC1.zip` to the provided hash. Extract using `python3 -m zipfile -e AutoForge-Release-v1.0.0-RC1.zip .`, run `sha256sum -c SHA256SUMS` and change into `autoforge`. For staff access from a trusted workstation use the existing private network or an authorized SSH tunnel such as `ssh -N -L 127.0.0.1:9443:127.0.0.1:9443 -L 127.0.0.1:8443:127.0.0.1:8443 USER@SERVER`. Verify the SSH host key and use a certificate hostname mapped to loopback on the workstation. No public ingress is configured.

## First installation on either platform

1. Follow [OWNER.md sections 1–2](OWNER.md) to create separate backup and MFA keys and install the private server and staff certificates. Store the CA signing key separately. Never copy keys to this folder. For conventional Linux Docker without UID remapping the container UID is 10001. For rootless or remapped Docker have the administrator confirm the mapped UID before granting access. The mapped account needs read access to required certificate and key files and write access to the backup directory. Use per-file ACLs. Never grant world access.
2. Choose the offline image procedure in OFFLINE.md or build from source. For a source build run the two build commands in OWNER.md section 3. On a new installation run `python3 checks/manage.py init` instead of the final Compose start command. It refuses existing state, checks the images and profile, and starts the private services. The service names must be api, worker and edge. Watch for unhealthy services. On a previously used machine back up and preserve the prior images before rebuilding.
3. Run the guided setup in OWNER.md section 4. Confirm the owner account, authenticator code and intake limit. Leave unapproved offers and automation off. Keep the system paused until the settings are reviewed. Use only synthetic customers.
4. On the trusted host visit `https://PRIVATE_HOST:9443/admin` using a staff certificate and MFA. Open **Paystack · USD payment settings** and confirm **Disabled**. The customer site is `https://PRIVATE_HOST:8443/`. Replace PRIVATE_HOST with the trusted certificate hostname. No real checkout is available.
5. Rehearse the nine offers using OWNER.md section 8. Review [payment handling](RELEASE.md#nigerian-merchant-and-pricing-gates) and [activation gates](ACCEPTANCE.md) before considering any change.

## Routine operating commands

From the release source directory, restore these path variables in every new shell. Paths contain no key material. Choose the actual private locations.

```sh
export FORGE_SECRETS="$HOME/autoforge-private"
export BACKUP_KEY_FILE="$HOME/autoforge-backup-key"
export BACKUPS="$HOME/autoforge-backups"
```

|Operation|Command|
|---|---|
|Start an existing installation| `python3 checks/manage.py start` |
|Check service and queue health| `python3 checks/manage.py status` |
|Restart after checking images| `python3 checks/manage.py restart` |
|Stop while preserving state| `python3 checks/manage.py stop` |
|Revoke sessions, grants, test approval and automatic delivery during an incident| `python3 checks/manage.py pause` then `python3 checks/manage.py stop` |
|Create and verify an encrypted snapshot after stopping| `python3 checks/manage.py backup` |
|Check a named archive offline| `python3 checks/manage.py verify --archive NAME.afb` |
|Restore to a previously unused recovered.db after stopping| `python3 checks/manage.py restore --archive NAME.afb` |

Use the private profile with this helper. Set AUTOFORGE_OFFLINE=1 for the supplied image set and keep it set in every shell on that installation. Never run two lifecycle operations at the same time. Restart policies recover exited processes while the Docker daemon runs. A failed health probe alone does not restart a process. Use the mTLS client and exit codes in OWNER.md section 7 for independent alerts. A paused state is intentionally reported unhealthy. Inspect errors with `docker compose -f compose.private.yaml logs --tail 50` locally. Keep logs private. If the API is unavailable during an incident, stop the stack first and follow OWNER.md section 6.

**Recovery and rollback** — Follow [RECOVERY.md](RECOVERY.md) before an upgrade and after a restore. Record the new archive filename and keep an independently verified encrypted copy. Resume the original only if the backup and verification succeeded. After restoring, recover the verified owner offline, then use `python3 checks/manage.py start --recovered` and append `--recovered` to all later start, restart, status, pause, backup and stop operations for that state. Omitting it selects the original database. Reconcile all receipts and incidents before resuming anything. Never use an older release to bypass a payment hold.
