# A2 recovery, retention and migration

For the optional signed EUR trial, follow the [serverless owner procedure](ORACLE-DEPLOYMENT.md#serverless-trial--owner-procedure). The second host, POSIX copy, fixed initial permit and power drill below apply only to the original strict Linux mode.

Use [the owner procedure](ORACLE-DEPLOYMENT.md) for initial setup. Choose an existing encrypted owner-controlled POSIX filesystem outside OCI, such as storage on a separately administered Linux machine already covered by the owner's budget. Confirm independent access, authentication, private transport, hard links, file and directory fsync, atomic rename, capacity, egress and retention. The host checks for a different mounted device, which alone cannot prove independence. Keep owner-only immutable copies elsewhere when possible. Do not automatically upload data. OCI volumes and same-tenancy object copies do not cover loss of the account. No free external service was verified for this owner.

On Ubuntu, monitor /var/lib/autoforge-a2/packages, /var/lib/autoforge-a2/backups and /mnt/autoforge-recovery. The controller stops routine work at 13 packages or 17 ledger files to leave one slot for shutdown. At 14 or 18 even a final archive refuses. No automatic deletion. Rotate only matching UTC sets after checking retention duties, preserving two independently restored generations and saving the current one. Treat abandoned partial files as private. The copy process verifies the temporary copy and links it exclusively. A conflicting existing file triggers review. After interruption, resume an already completed package using the following on Ubuntu. Never run a parallel restore against an active ledger.

```bash
cd /opt/autoforge
read -r -p 'Completed package UTC stamp: ' STAMP
[[ "$STAMP" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
sudo python3 -B -c 'from checks.a2 import BASE,REMOTE; from checks.a2_archive import replicate; import sys; replicate(BASE/"packages",REMOTE,sys.argv[1])' "$STAMP"
```

## Export and isolated restoration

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
