# Security review · RC1

Private rehearsal only. The application review and static analysis were performed during development. Independent third-party review, host hardening and image OS advisory assessment remain open.

- Synthetic payment fixtures cover signed events, independent verification, domain and order checks, duplicate delivery prevention and reconciliation. The live credential source remains closed. Test the provider separately after authorization. Confirm real event shapes, settlement amounts and refund or dispute decisions with the merchant before accepting money.
- The private Compose rehearsal checked TLS, staff client certificates, MFA, ownership, intake pause, grant replay and logout. The offline recovery drill checked a retained workbook, disabled identity and revoked grant. These results do not establish the safety of a public endpoint.
- The locked Python dependency audit reported no known vulnerabilities in its advisory snapshot. Bandit reported zero high, 19 medium and 189 low findings. Medium items cover XML parsing in render and verification code (10), URL handling (3), temporary paths (3) and formatted SQL (3). Review the included report before launch. Keep template input trusted, restrict diagnostic URLs to authorized targets, isolate temporary files and allow only fixed SQL identifiers. Recheck these assumptions after changes.
- Keep the owner archive private. Anyone controlling Docker can access mounted data. Protect the host, backup keys and MFA material separately. Repeat dependency, secret and container scans against current advisories and verify restore on a separate encrypted host before commercial use.

## Historical Phase 5 review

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

## Phase 6 security assessment

**Independent human review remains open.** The implementer ran separate static-analysis and dependency tools and reviewed the findings. These results are suitable for private testing. They do not constitute independent certification or authorization to handle money or personal records.

|Check|Evidence and disposition|
|---|---|
|Bandit across Python sources and tests|No high-severity findings or skipped-file errors. 16 medium and 147 low findings. Nine XML warnings concern internal rendering and test parsing. Three SQL construction warnings involve fixed table lists in tests and backup reporting. Two URL warnings use loopback browser harnesses. Two temporary-path warnings refer to isolated container tmpfs options. Keep XML ingestion restricted to trusted generated inputs. Review the low findings including local process execution, path lookup, test assertions and fixture constants before launch.|
|pip-audit|No known vulnerabilities reported for the 12 pinned application dependencies using the hash-locked requirements and local advisory cache. This can miss newly published advisories, application logic flaws and system packages.|
|Targeted credential scan|No selected private key, AWS, GitHub or Paystack patterns detected in the locally reachable objects scanned at runtime revision b920d97. This is a limited pattern check. Operator media and historical remote-only objects were outside the scan.|
|Access controls|The private owner panel kept checkout disabled without a host policy. A simulated operator could not access the payment controls. Owner opt-in binds to the policy digest. Expiry, revocation, emergency pause and encrypted restore require fresh checks. Test credentials stay off the browser.|
|Settlement|Signed synthetic refund and dispute fixtures tested replay, grant revocation, order mismatch, manual clearance, persistent withholding and global pause. No provider callback or real settlement was observed. A pending lookup cannot establish refund or chargeback status. Require independent provider evidence before decisions.|
|Recovery|Disposable Compose tested restart, encrypted restore, revoked access and paused recovery. The isolated rollback drill used the prior main image pair. Incoming notices after a snapshot must be reconciled before resuming delivery.|

### Review for an independent assessor

Use the checksum-verified release in an isolated lab with synthetic records. Re-run the locked dependency audit with fresh data, scan the Python and nginx image layers including LibreOffice and Debian packages, verify the build provenance, and check the target host's disk encryption, MFA recovery, client-certificate revocation, Docker privileges and cgroup limits. Verify the listener addresses from a separate machine. Confirm the access matrix for buyer, second buyer, operator, viewer and owner. Review grant races, duplicate and out-of-order callback behavior and persisted holds across backup and rollback. Test an off-host restore and loss of the primary server. Document evidence, remediation and reviewer identity against the exact release SHA. Keep provider access off until approved. No independent reviewer, production host or off-site alert service was engaged.
