# Phase 5 security review

**Disposition — controlled private rehearsal only.** This review covers the application, first-party scripts, edge and container configuration, dependency inventory and recovery procedures. It combines source review, automated analysis and functional checks using synthetic inputs. No public host, provider account, external infrastructure or owner secrets were inspected. This is not an independent penetration test or security certification.

## Findings and action

|Priority|Area|Evidence and decision|
|---|---|---|
|High|PDF validation|The initial package audit reported CVE-2026-150312 for pypdf 6.21.4. Updated to 7.2.0. Retain bounded inputs and trusted producers. No customer file uploads.|
|High|Data separation|The original startup check relied partly on temporary shop sessions. The CLI now writes mutually exclusive profile markers transactionally, refuses demo startup on an account database and rejects unowned private orders. Legacy databases need a verified backup and ownership review before migration.|
|High|Administrative control|Guided setup verifies the owner's authenticator. Emergency shutdown atomically pauses operations, revokes sessions and grants and clears automatic approvals. Private intake holds prevent new orders and checkout, preserving the ability to review pending receipts. Recheck the database for already committed actions after shutdown.|
|Medium|Supply chain|The Python image now uses a pinned digest. All 12 application wheels are locked by SHA-256 for Linux amd64 CPython 3.12. The repeated pip-audit check reported no known advisories for those 12 distributions. The base installer pip 25.0.1 produced additional advisory entries. Runtime builds run pip check and remove pip before use. The base layers and build environment still require review.|
|Medium|Office parsing|Added defusedxml parsing for internal Office package checks. The renderer still parses the server-generated, escaped template for quality checks. Only trusted templates and schema-validated fields are supported.|
|Medium|Monitoring|A client-certificate protected status route and standalone probe report bounded aggregate health. Alerts include low disk, stale worker claims, delayed retries, failed jobs, security denial bursts and urgent support. The gateway's own rejected requests are outside the application count. Connect and test an independent receiver before release.|
|Medium|Input and logging|Duplicate JSON keys and ambiguous order headers fail closed. Bounded request bodies require exact lengths. The in-memory denied-peer map now has a ceiling. Old events and database size still require retention and capacity monitoring.|
|Medium|Recovery|Encrypted restore authenticates the archive and checks database integrity before reopening. Restored accounts are disabled. Require identity checks and fresh grants. Never run the prior image with production data until it has passed the current security review.|

## Verification boundaries

- **Access.** Reviewed password hashing, staff MFA and replay counter, opaque session fingerprints, 15-minute expiry, login rotation, logout, account disable and recovery, operator and viewer permissions. The proxy terminates TLS on loopback. Its staff listener requires a valid client certificate. Direct backend access would invalidate the header trust model. Isolate the Docker network, restrict Docker privileges and enforce certificate revocation. A client certificate authenticates access to the listener. Staff operations still require account authentication. The monitor path intentionally requires only the staff certificate.
- **Order and payment.** Checked server prices, integer subunits, customer-bound request keys and immutable service snapshots. Paystack test events use a raw-body signature and a second server-side lookup. The test domain, amount, currency, reference, provider and prior receipt determine acceptance. Stripe test fixtures stay separate. No live integration exists. Uncertain checkout initialization must be reconciled. Disputes still need operator action.
- **Fulfilment.** Verified approved first-attempt delivery, manual holds, customer isolation, consumed grants and recovery. The worker renews and fences claims. File content, size, type and digest are checked. The converter has no external network in the worker and inherits resource limits. It still runs under the worker UID and shares filesystem access. Assess separate conversion storage and stronger process isolation before admitting untrusted templates or content.
- **Backups and secrets.** Reviewed GCM authentication, non-overwriting targets, backup key separation, disabled restored credentials and host-only pause. The tracked working tree scan found no matching private key blocks, AWS access IDs, GitHub token patterns, Paystack credential literals or tracked credential and database filenames. The check excludes operator files and historical commits. Run a full history and image secret scan before release. Never share Compose environment dumps, logs containing identifiers or decrypted snapshots.
- **Static analysis.** Bandit 1.9.4 scanned Python at 5a8355c with no parsing errors. It returned zero high and 14 medium findings. Nine concern XML parsing in trusted rendering or tests, two concern loopback browser checks, two concern test queries with fixed table names, and one concerns the disposable container temporary mount. Lower-severity findings include test assertions, subprocess usage and fixture credentials. No findings were suppressed in the scan. Use a trusted tool path for LibreOffice, Poppler and Docker. Never run acceptance with Python optimization that disables assertions.
- **Container review.** Inspected the API and worker image users, package inventories, build inputs, proxy version, private port bindings, read-only mounts, dropped capabilities, no-new-privileges, restart behavior, health checks, secret mounts and offline worker. The edge uses the pinned Nginx 1.28.3 image and Compose overrides its user to 10001. The API and worker run as 10001. The runtime image is built from a fixed Python base but Debian packages still resolve on rebuild. Recheck the Office version guard, fonts and change inventory on every rebuild.
- **Residual risk.** No full Debian or Alpine vulnerability database scan, native Office compatibility certification, independent infrastructure assessment, sustained-load test or live incident exercise was completed. The test host cannot establish enforcement of all requested cgroup limits. The Python HTTP server and single-host SQLite queue are for a small controlled environment. Review availability, concurrency, alert escalation, privacy and disaster recovery on the actual host before commercial authorization.

## Repeat independently

Run in an isolated environment with Bandit and pip-audit installed separately from the application. Record tool versions and advisory dates. Re-run scans whenever dependencies change.

```sh
bandit -r . -x './.git,./.venv' -f json -o /tmp/autoforge-bandit.json
pip-audit --strict --no-deps --disable-pip -r requirements-linux-amd64.lock
docker image inspect autoforge-sandbox:local autoforge-worker:local --format '{{.Id}} {{.Config.User}}'
docker run --rm --network none --read-only autoforge-worker:local dpkg-query -W
```

Review every reported item. A successful Python scan covers the locked Python package versions only. Preserve the exact image IDs together with both inventories. Report suspected incidents privately, pause operations, preserve evidence and revoke affected access before resuming.

## USD policy review, 25 December 2026

The private application uses USD only. The default Compose file mounts no payment material. The optional test overlay requires both an external test key and an expiring, key-bound approval. The API checks the files again on each request and the HTTP client checks at the network boundary. A signed event must agree with the independently retrieved transaction ID, amount, currency and reference. Synthetic transport injection is limited to trusted code. No public input selects a transport.

The approval is a local operator attestation. Anyone with host administration or write access to both files can replace it. Protect the host, clock, mount directory and secret source independently. Revocation cannot recall requests already sent. The monitor reports only aggregate exceptions. Payment review in the staff dashboard contains order references. Restrict staff certificates, watch failed logins and reconcile unresolved reservations. No test has established merchant status, settlement, provider callback reachability or live safety.
