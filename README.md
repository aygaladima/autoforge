# autoforge
Autonomous digital business and service automation platform

## Local sandbox handover

Use Python 3.12 from the repository root on a private machine.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
DB=:memory: python app.py demo
```

The demo creates a synthetic order, signs a simulated provider event, drains queued work, checks the sample guide byte for byte, grants access and redeems the grant. Always use a separate demo database since demo drains all queued jobs. No external accounts or AI subscription required.

For a disposable container run `docker build -t autoforge-demo .` then `docker run --rm autoforge-demo`. The image runs tests at build time. Mount a private named volume at /data to persist demo runs.

## Operator API

Run the following locally. Start the worker in a second terminal with the same virtual environment and working directory using `python app.py worker`. Initialize the server first. Only the server needs secrets.

```sh
export ADMIN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export PROVIDER="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py serve
```

Use a local HTTP client on 127.0.0.1 port 8080. Keep secrets out of URLs, logs and shell history. Admin routes require Authorization header value `Bearer <ADMIN>`. No request body except on webhook.

|Request|Effect|
|---|---|
|POST /simulate|Create a paid sample order and return its id|
|POST /orders|Create pending demo order for separate webhook testing|
|POST /webhook|Send v1 payment JSON with X-Signature set to lowercase hex HMAC-SHA256 over exact body using PROVIDER as UTF-8 key. Identical replay returns applied false.|
|GET /|JSON dashboard with order IDs, status, verified minor units and attempts|
|POST /retry/{id}|Requeue after correcting a production exception|
|POST /approve/{id}|For ready orders issue a replacement ten-minute, single-use token|
|GET /download/{id}|Use Bearer with the download token instead of ADMIN. Returns sample content in JSON.|

Invalid credentials or grants return 403. Bad events or invalid transitions return 400. Inspect the audit table for state changes and payments for verified receipts. Three failed production attempts require review. Restart a stopped worker to resume queued work. Reissue expired grants before delivery. Redemption consumes the grant even if the client disconnects. Investigate interrupted delivery manually.

## Backup and restore

Stop both processes. Copy sandbox.db (or the DB path override) into private storage with restricted permissions. Preserve the current file separately before restoring. Check the restored copy with Python sqlite3 PRAGMA integrity_check and PRAGMA foreign_key_check. Require ok and no foreign key errors. Revoke restored tokens by setting files.token_hash to NULL and committing. Reconcile any activity since backup before restarting the server and worker. Rotate both secrets on compromise.

This single-operator loopback sandbox has no TLS or real provider connection. Never expose it publicly. Only the synthetic product is implemented. Service production, growth adapters, real provider reconciliation and multi-user administration remain outside this demo.

On hosts with a private certificate authority, supply the trusted CA bundle at build time using `docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t autoforge-demo .`. The bundle is mounted only during dependency installation.
