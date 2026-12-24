# Phase 2 private installation

This release is a synthetic sandbox for a single trusted machine. No ChatGPT subscription, hosted automation or AI key is needed. Use Linux, Docker with Compose v2, and a private volume on a local filesystem. Do not publish either listener. Never use personal data or live keys here.

## Install and exercise

From a clean checkout run the following in a private shell. Store unique secrets in a private secret manager for reuse. Never paste them into project files, build arguments or support logs.

```sh
export ADMIN="$(openssl rand -hex 32)"
export PROVIDER="$(openssl rand -hex 32)"
export VIEWER="$(openssl rand -hex 32)"
docker build -t autoforge-sandbox:local .
docker compose up -d --wait
docker compose ps
```

If the builder requires a private root CA, add the BuildKit CA option in README.md. All three processes use the same image and SQLite volume. Recreate all services together after a build. For a native installation use Python 3.12, install requirements.txt in a clean virtual environment and launch python app.py serve, python app.py shop and python app.py worker in separate terminals with the same absolute DB path. Only the API needs secrets. Keep BIND unset on the host.

* Visit http://127.0.0.1:8090/products or /services. Choose one of the four versioned offers. Inputs here intentionally customize synthetic examples only. A signed local simulation verifies payment. Refresh My order, download once and read the guide. Each new order needs a fresh private browser context. A session lasts 30 minutes. Its random cookie grants access to one order. Restore invalidates sessions.
* Visit http://127.0.0.1:8080/admin and enter ADMIN or VIEWER. Browser sessions expire in 15 minutes. Sign out revokes the current session. Direct bearer API access remains available for compatibility. Rotate all static keys by restarting the API. Twelve denied attempts from a peer within one minute throttle access. A shared proxy can cause shared lockouts.
* Use Operations view for inventory, jobs, verified amounts, draft campaign records, storefront activity, escalations, security events and audit. Detail panels show up to 100 recent records. Reconciliation compares stored receipts to orders only. The overview never returns requirements, artifact bodies, grant hashes or raw payment payloads.
* A worker claim lasts 120 seconds. Production runs outside write transactions. Expired claims are recovered by the next worker tick. Stale owners cannot publish. Only one artifact may be committed per job. This gives at-least-once computation. Do not attach non-idempotent remote actions. Operator Retry resets failed jobs after review. A template mismatch requires the original revision and database together. Never edit snapshots.
* For interrupted downloads, verify the order and recipient privately. Operator Reopen changes a delivered order to ready and records the event. The same active customer session can download again. Alternatively approve a replacement grant for GET /download/{order_id} using the grant as Bearer. Grants expire in 600 seconds and rotate on approval. Do not expose them in URLs. Only trusted operators should reissue after independent identity checks. No automated recipient verification after session loss.
* Run docker compose exec worker python app.py health and check API and worker health via docker compose ps. Stale heartbeats and unresolved failures require operator intervention. The worker has no network. Container restart policy handles process exit. Watch volume capacity, failed jobs and lease expirations.

## Backup, migration and retention

Stop all writers before an upgrade. Take a protected copy of the entire old volume before first launch. Version 2 of the original queue schema is retained. storage.sql adds side tables and the artifact-v1 marker in place. The first startup hashes legacy files. Only migrate from trusted backups. Missing historic service bindings cannot be reconstructed. Quarantine any unbound service order and recover from an authoritative snapshot.

Example stopped-stack exercise with fresh filenames inside the volume

```sh
docker compose stop
docker compose run --rm --no-deps worker python maintenance.py backup /data/state.db /data/checkpoint.db
docker compose run --rm --no-deps worker python maintenance.py restore /data/checkpoint.db /data/verified.db
```

Export the verified backup to separately encrypted private storage and keep the matching application revision. Keep the original database untouched. Restore checks SQLite, foreign keys, snapshot bindings and file hashes, invalidates grants and customer sessions and expires claims. Ignore any output from a failed command. Reconcile transactions since the backup. For cutover use the verified copy as the DB path for every service, then restart together. Roll back by restoring the prior image and volume pair. Test recovery regularly.

Only after the owner approves a retention policy, use python maintenance.py purge DB_PATH UNIX_CUTOFF_SECONDS offline. It deletes delivered files and associated requirements older than the cutoff by artifact creation time. It preserves financial and audit history, pending work and exception evidence. Expired session rows are cleaned. This is logical deletion. Apply a separate retention policy to backups and retired volumes. Never commit database files or copies.

## Release blockers

Production hosting requires HTTPS, isolated customer identities, individual operator accounts and MFA, managed secrets, encrypted backups, enforced retention, external monitoring and an approved incident plan. The current HTTP services and shared local database assume all three processes are trusted. Do not put them directly on the public internet. Active malware scanning, independent verification of product rights and provider sandbox transactions remain outstanding. The parser accepts trusted generator output only. No uploads or live checkout.

## Provider checks

[Paystack's official OpenAPI specification](https://github.com/PaystackOSS/openapi/blob/e12cea91b1c122a147d9af60b44e093348906dc7/dist/paystack.yaml) specifies bearer authentication, GET /transaction/verify/{reference}, VerifyResponse and NGN minor amounts in kobo. The dormant PaystackTest verifier accepts only an existing NGN order with its server-created ID as the reference. It rejects redirects, live domains, mismatches and non-success results. Tests inject a synthetic transport. No Paystack endpoint is exposed. The catalogue is USD only. Agree NGN pricing, merchant eligibility, account configuration and test checkout initialization before end-to-end verification. No currency conversion is implied. Stripe test fixtures remain supported. Neither provider was contacted for payment processing.
