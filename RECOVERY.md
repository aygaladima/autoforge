# Backup, recovery and rollback

**RC1 offline installations** — follow [OFFLINE.md](OFFLINE.md) for image import and restore. Set AUTOFORGE_OFFLINE=1 in each shell and insert `-f deploy/offline.yaml` after `-f compose.private.yaml` in direct Compose commands. Skip the source rebuild when using the verified images.

These instructions use the private Compose project. Use an approved maintenance window. Practice on synthetic data first. The operator needs the exact matching source, image pair, certificates, MFA key, backup key, configuration and reviewed USD catalogue. Keep the NGN overrides disabled. Secure them independently. The encrypted archive contains SQLite data only.

## Before changing a release

1. Record the installed source revision and both image IDs. Preserve copies of the **currently running** images before building the next version. Use unique release labels for permanent archives. The temporary pre5 labels below are intended for one rehearsal.
2. Pause from the staff dashboard, reconcile all receipts and orders, then stop all writers. Use emergency pause for an incident. Do not assume an order paid after the snapshot will be in the restored database.
3. Choose a fresh backup filename on encrypted storage. Ensure the mapped worker UID can write there and read the backup key. Set FORGE_SECRETS and BACKUP_KEY_FILE as in OWNER.md.

```sh
docker image tag autoforge-sandbox:local autoforge-sandbox:pre5
docker image tag autoforge-worker:local autoforge-worker:pre5
docker image inspect autoforge-sandbox:pre5 autoforge-worker:pre5 --format '{{.Id}}'
docker compose -f compose.private.yaml stop
export BACKUPS="$HOME/autoforge-backups"
mkdir -p -m 700 "$BACKUPS"
export SNAPSHOT="$(date -u +%Y%m%dT%H%M%SZ).afb"
```

Use the worker image offline. These commands assume the default database name. Substitute the active path if a recovery override is in use. A private administrator must set the mapped UID permissions described above before continuing.

```sh
docker compose -f compose.private.yaml run --rm --no-deps \
  -v "$BACKUPS:/backup" -v "$BACKUP_KEY_FILE:/run/backup-key:ro" \
  -e BACKUP_KEY_FILE=/run/backup-key worker \
  python vault.py backup /data/state.db "/backup/$SNAPSHOT"
```

Copy the archive to an approved independent encrypted location. Protect it from modification and deletion. Record its timestamp, checksum, retention deadline and responsible owner. Never store the key alongside the archive. Rehearse restoration after each release and after any storage change. Review a recovery point objective and maximum downtime with the owner before launch.

## Verify a new archive and its independent copy

Before relying on a backup, check it using the matching worker. This example reads only the selected archive and the backup key. It does not mount the application database, start a service or contact a provider. Keep the host and its swap encrypted. The temporary filesystem needs room for two uncompressed copies plus SQLite work files. Increase the example memory allowance only after reviewing the host capacity.

```sh
docker run --rm --pull=never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m \
  --mount "type=bind,source=$BACKUPS/$SNAPSHOT,target=/verify.afb,readonly" \
  --mount "type=bind,source=$BACKUP_KEY_FILE,target=/run/backup-key,readonly" \
  -e BACKUP_KEY_FILE=/run/backup-key autoforge-worker:local \
  python vault.py verify /verify.afb
```

Expect exit code zero, verified and paused both true, and counts of orders, payments, jobs, service snapshots and artifacts. Compare them to the known source at snapshot time. A valid but older archive can pass. Repeat on the independent copy by changing BACKUPS and SNAPSHOT to its location. Never give the decryption key to the monitoring host. On failure keep the original database intact and the last verified copy available. Check storage space, file permissions, the selected key and the matching image version. Do not deploy an unverified restore.

Verification authenticates the archive and restores to temporary storage, checks the database, service bindings and artifact ownership, and confirms that sessions, grants, active claims and automation approvals are cleared and accounts disabled. Delivered files removed under the recorded retention procedure may be absent. It does not prove that the original business records were accurate. It also does not replace a full recovery exercise on another machine.

## Restore into a new path

Stop all services first. Restore with the matching image pair. A damaged archive or existing output path must fail. Keep the original volume and archive. Use a fresh target every time.

```sh
docker compose -f compose.private.yaml run --rm --no-deps \
  -v "$BACKUPS:/backup:ro" -v "$BACKUP_KEY_FILE:/run/backup-key:ro" \
  -e BACKUP_KEY_FILE=/run/backup-key worker \
  python vault.py restore "/backup/$SNAPSHOT" /data/recovered.db
```

The restored database starts paused with expired claims, revoked sessions and grants, disabled accounts and no automatic approvals. Integrity checks cover SQLite, foreign keys, order bindings and stored digests. Keep the site offline until the recovered state is checked. Use the override below for **every** subsequent command targeting that recovered file.

```sh
docker compose -f compose.private.yaml -f deploy/recovered.yaml run --rm --no-deps api python owner.py status
docker compose -f compose.private.yaml -f deploy/recovered.yaml run --rm --no-deps api python access.py recover OWNER_LOGIN
docker compose -f compose.private.yaml -f deploy/recovered.yaml up -d --wait
```

Replace OWNER_LOGIN with the independently verified existing owner. Recover each buyer only after identity checks. Verify the health and pending queue, then compare the payment ledger with receipts since backup. Resolve duplicates and disputes before resuming. Reapprove each automation rule explicitly. Keep checkout disabled. A failed-job health check may prevent the wait command from succeeding until operators address exceptions.

## Roll back an upgrade

Before returning to a release predating payment cases, preserve the current database and all notices. Earlier versions cannot enforce those holds. Keep the older version offline, paused and disconnected from Paystack. Do not resume deliveries until all outstanding exceptions are reconciled and equivalent holds verified on the target release. Do not restore historical authorization files. The current restore clears the USD test approval. A second restore needs another fresh target. Never overwrite recovered.db or silently return to state.db.


Pause the candidate, preserve its database and payment records, and stop all writers. Restore the previous reviewed source and configuration, including the previous price file and proxy. Retag the recorded matching API and worker images as local. Never point older code at a changed database. Use a new copy of the pre-upgrade archive with that release's recovery tooling. Check both services use the same restored path. Reconcile all post-snapshot events and recheck session revocation before opening intake. If a previous image contains a known security issue, use it only in an isolated drill. Remain offline until an approved safe version is ready.

The automated exercise `python3 checks/rollback.py` expects local, distinct pre5 and local image pairs. It creates a disposable volume, runs the old and new applications in separate networkless containers, restores an encrypted snapshot twice, verifies the original remains unchanged, and checks exactly one payment, job and buyer-bound download. It never mounts the operational volume. `python3 checks/restore.py` separately exercises interrupted jobs, customer recovery and revocation. These drills do not prove recovery from loss of the physical host.
