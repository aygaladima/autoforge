# Offline installation and disaster recovery · v1.0.0-RC1

This package targets Linux AMD64 containers on Linux x86-64 or Windows 11 x64 with WSL 2 and Docker Desktop. See [START-HERE.md](START-HERE.md) for the machine and certificate prerequisites. Do not load any untrusted Docker archive. Compare the outer ZIP SHA-256 to the value provided by the owner through a separate trusted channel. In the extracted folder run the following commands before copying any secrets.

```sh
sha256sum -c SHA256SUMS
docker version
docker compose version
docker system df
docker image load -i offline/runtime.tar.gz
cd autoforge
export AUTOFORGE_OFFLINE=1
python3 checks/preflight.py
```

Keep the folder structure. The preflight reads ../offline/images.json and checks all three IDs, architecture, the pull policy and application source. It runs temporary containers with networking disabled. A failure is a stop condition. The offline override sets pull_policy to never. The versioned tags preserve earlier :local builds. If these RC1 tags already name different images, record and retag the old images before importing.

## New machine

1. Prepare host encryption, synchronized time, Docker access, Python 3.12 and trusted certificates. Keep the local filesystem private. See OWNER.md sections 1–2. Set FORGE_SECRETS, BACKUP_KEY_FILE and BACKUPS using absolute Linux paths. Check the mapped container UID. Do not relax permissions.
2. In every terminal export AUTOFORGE_OFFLINE=1. Use `python3 checks/manage.py init` only on a new deployment. Do not initialize an empty store during recovery. Use the helper for later lifecycle operations. For direct Compose operations always include both files, as below.

```sh
docker compose -f compose.private.yaml -f deploy/offline.yaml exec api python owner.py setup
docker compose -f compose.private.yaml -f deploy/offline.yaml exec api python access.py customer buyer1
python3 checks/manage.py status
```

3. Keep intake paused for review and all payment overlays off. The worker and API run continuously under Docker. Use the browser addresses in START-HERE.md. Run this rehearsal independently, without any real database, network, payment key or authentication service.

```sh
docker run --rm -i --pull=never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m -e PYTHONPATH=/app \
  autoforge-worker:1.0.0-rc1 python - < checks/rehearse.py
```

## Lost host or damaged state

The ZIP contains no real database or secret. Preserve verified encrypted archives on separate media, with the key, MFA key, staff certificates and configuration secured independently. Back up the acquisition register separately with its writers stopped. Preserve suppression history. Do not open a blank marketing register after losing consent records. Stop all writers and timers before recovery. Preserve the original volumes. Follow [RECOVERY.md](RECOVERY.md) for identity checks, rollback and reconciliation. Use the offline helper below in place of the online image commands. Replace NAME.afb with the selected verified archive.

```sh
export AUTOFORGE_OFFLINE=1
python3 checks/manage.py verify --archive NAME.afb
python3 checks/manage.py restore --archive NAME.afb
docker compose -f compose.private.yaml -f deploy/offline.yaml -f deploy/recovered.yaml run --rm --no-deps api python access.py recover OWNER_LOGIN
python3 checks/manage.py start --recovered
python3 checks/manage.py status --recovered
```

Use an unused recovered.db path and verify the original owner's identity before the recover command. All later commands for that database require --recovered or the final Compose override. Keep the application paused. Compare counts, post-snapshot transactions, support incidents, open holds and delivered files against independent records before any restart of sales. A rollback needs the previous reviewed archive and its matching pre-upgrade backup. The RC1 images cannot recreate a missing older release.

## Offline dependencies and build boundary

The runtime archive contains the private API, the worker including LibreOffice and PDF tools, and nginx. The wheelhouse provides all 12 hash-locked application dependencies for CPython 3.12 on Linux AMD64. Use this optional environment for local acquisition and operator tools.

```sh
python3 -m venv "$HOME/forge-rc1-tools"
. "$HOME/forge-rc1-tools/bin/activate"
python -m pip install --no-index --find-links ../offline/wheels --only-binary=:all: --require-hashes -r requirements-linux-amd64.lock
python -m growth.desk check
```

The host must already have venv, pip, timezone data for Africa/Lagos and required OS components. Installing or updating Windows, WSL, Docker, Linux, Python, certificates, browser automation, systemd or advisory databases may need network access. Cold source builds require Docker image, Python and Debian registries or trusted local mirrors. Follow OWNER.md section 3 for the build order. The Python base and gateway are pinned by digest and the Python wheels by hash. Debian packages can change between builds. Retain the exact RC1 archive for repeatable recovery. Rebuilding Office originals also needs the optional authoring tools in production/PORTFOLIO.md. These are unnecessary for fulfilment. No network is needed for local order processing or offline restore once prerequisites, state and keys are present. Paystack, external alerts, external trust services and real public channels require connectivity and separate approval.
