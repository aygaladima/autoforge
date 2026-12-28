**Phase 9 · existing Frankfurt A2** — [Use the trial runbook](OCI-A2-TRIAL.md). Promotional credits only. Persistent startup and cloud power control are blocked pending verification.

**Phase 8** — [Private Linux ARM64 on OCI A1](OCI-A1.md). Use the matching build and procedures for your architecture.

**v1.0.0-RC1 installation** — [Start here for Windows 11 and Linux](START-HERE.md). Use the private profile only. The developer sandbox examples below are separate.

# AutoForge

**Private release candidate.** Start with the [owner guide](OWNER.md). Review [technical acceptance and activation gates](ACCEPTANCE.md), [backup and rollback](RECOVERY.md), [security review](SECURITY-REVIEW.md) and [technical setup](RELEASE.md). The system runs independently on a private Linux host. Live payments, public sales and external campaigns are disabled.

|Profile|Access|Use|
|---|---|---|
|Private Compose|Customer HTTPS on 8443 and staff mutual TLS on 9443|Individual accounts, authorized test checkout and file delivery|
|[Local demo](OPERATIONS.md)|HTTP on 8090 and 8080|Synthetic sample orders and local demonstrations only|

Keep separate databases. The instructions below are for the disposable local demo only.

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

Stop all demo writers and follow [sandbox maintenance](OPERATIONS.md). Use [encrypted recovery](RECOVERY.md) for private accounts. Never copy a running database or reuse a restored grant.

This local sandbox has no TLS or real provider connection. Never expose it publicly. Synthetic product and service examples are available. Real production, provider reconciliation and per-user accounts remain outside this demo.

On hosts with a private certificate authority, supply the trusted CA bundle at build time using `docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t autoforge-demo .`. The bundle is mounted only during dependency installation.

## Dashboard and independent deployment

Use the local server above and open http://127.0.0.1:8080/admin. Optionally set VIEWER before launching the server for read-only access. Enter ADMIN or VIEWER in the local form. Tokens stay in page memory. Sign out after use and rotate credentials by restarting with fresh values. Only use synthetic data and a private browser. GET /overview returns role, order list, offers and health. POST /simulate accepts optional X-Kind and X-Offer headers, defaulting to product and p1.

For the three local demo containers, first stop any host processes on port 8080. Use distinct random secrets in the current shell. Never commit them or share Compose inspection output.

```sh
export ADMIN="$(openssl rand -hex 32)"
export PROVIDER="$(openssl rand -hex 32)"
export VIEWER="$(openssl rand -hex 32)"
docker build -t autoforge-sandbox:local .
docker compose up -d --wait
docker compose ps
docker compose exec worker python app.py health
```

Compose publishes the API only on host loopback. The worker has no network. All three share /data/state.db in a named volume. Use docker compose down to stop while preserving state. Before upgrading, stop all three services and back up the volume. Schema v2 adds retry times and worker heartbeat automatically. To roll back, restore the pre-upgrade backup and prior code together.

Retries occur after 5 and 10 seconds. On the third failure, review the audit and resolve the cause before choosing Retry. Worker health exits nonzero on a missing or stale heartbeat (15 seconds) or unresolved failures. Inspect docker compose logs and restart a stalled worker with docker compose restart worker. Health checks do not restart unhealthy processes by themselves. Run python checks/browser.py with Playwright and Chromium installed and port 8080 free for an optional isolated UI test.

## Optional Stripe test webhook

The native server enables POST /stripe-test only when STRIPE_TEST_SECRET contains a dedicated test endpoint signing secret. Keep this disabled for live credentials. Use a local Stripe test forwarder only in an authorized test account. Create a pending order via POST /orders and associate its id with metadata.order_id on a test PaymentIntent for the matching amount and currency. The handler verifies the raw body and Stripe-Signature within 300 seconds, requires test flags on both objects, accepts payment_intent.succeeded only and deduplicates by PaymentIntent ID. Keep clocks synchronized. Reconcile mismatches against test records before retrying. This is fixture-tested inbound processing only. No hosted checkout, provider API lookup, refunds, public ingress or live processing is configured.

See [private deployment and release gates](RELEASE.md) for the account-based test profile and offline converter.
