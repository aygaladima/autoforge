# Private release technical guide

Start with [owner setup](OWNER.md). See [current acceptance and commercial gates](ACCEPTANCE.md).

This is a pre-production build. Only the synthetic sandbox and the isolated, account-based test deployment are authorized. Use one trusted Linux amd64 machine, local disk and a private network. Neither path needs ChatGPT, an AI subscription or a hosted scheduler. Never expose the sandbox listeners on ports 8080 or 8090. Do not connect the two profiles to the same volume.

## Install from a reviewed checkout

The locked container build targets Linux amd64 and CPython 3.12. Install Docker Engine with Compose v2, Linux seccomp, resource controls and a synchronized clock. Use Python 3.12, Chromium, Playwright, OpenSSL and the root requirements for local verification. Record the Git revision, base image digests, package versions and built image IDs. Keep both images together for rollback. Resolve updates, scan dependencies and pin approved digests before release. Python wheels are locked by hash for the target platform and the base images are pinned by digest. Debian packages still resolve at build time.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements-linux-amd64.lock
python -m unittest discover -v
python -m unittest growth.check_listings -v
python checks/customer.py
python checks/browser.py
python -m growth.private_journey
docker build -t autoforge-sandbox:local .
docker build -f Dockerfile.worker -t autoforge-worker:local .
docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m --cap-drop ALL -e PYTHONPATH=/app autoforge-worker:local python checks/exports.py
python checks/restore.py
python checks/private.py
```

The restore check runs two isolated worker containers against a disposable volume, recovers to a new database and removes its test volume. It verifies a completed service and an interrupted service without resupplying customer fields. The last command creates a temporary project, private test certificates and synthetic accounts, binds only to loopback, then removes its own volumes. Ports 8443 and 9443 must be free. A builder behind a private CA may need the BuildKit option from OPERATIONS.md for both builds. The worker image copies the application and Python packages from the API build and installs LibreOffice, fonts, libseccomp and Poppler. The default sandbox image has no converter.

### Prepare a persistent private instance

1. Prepare an external directory accessible only to the deployer. Set FORGE_SECRETS to its absolute path. Use a protected secret mount with files readable by the mapped container UID 10001. Never put secret values in Compose, a checkout, ticket or browser URL.
2. Supply a trusted server chain in chain.pem, its matching key in key.pem and a separate trusted operator client CA in staff-ca.pem. Use a hostname in the server certificate that resolves privately to the loopback endpoint or an approved tunnel. Give each staff member an individual client certificate. Validate expiry and revocation procedures. The disposable test certificate is unsuitable for persistent use.
3. Supply mfa.key as a Fernet key from a secure key store. Keep the backup key separate. Keep the default private profile free of payment keys. Use encrypted host storage for the volume, temporary files and swap.
4. Start the private project and provision accounts locally. The command prompts for a unique long password and an authenticator seed. Staff must enroll TOTP. Provision identifiers after verifying the recipient privately. Make a first owner, then operators, read-only viewers and customers. No public registration.

```sh
chmod 644 deploy/nginx.conf
docker compose -f compose.private.yaml up -d --wait
docker compose -f compose.private.yaml exec api python owner.py setup
docker compose -f compose.private.yaml exec api python access.py customer customer1
docker compose -f compose.private.yaml ps
docker compose -f compose.private.yaml exec worker python app.py health
```

Use the same access.py command with disable and the login to revoke all its sessions. Staff sign in on the client-certificate listener at https://HOST:9443/admin with login, password and current code. Never grant direct network access to the API. It trusts the proxy headers in this profile. Nginx on 8443 permits only customer and test payment routes. A separate 9443 listener requires a staff certificate. Rotate by provisioning replacement keys, certificates and accounts and retiring old accounts. Re-enroll authenticators before retiring their encryption key.

### Customer and owner setup

1. Use the private customer listener at `https://HOST:8443/`. No extra asset build is required. Sign in with a provisioned customer account. Choose an offer, format and checkout currency. Enter synthetic requirements. Confirm the quoted amount. Under My orders check that exactly one pending order appears. A document currency field only labels document contents.
2. Each selection has a random request key. A retry of the same submission returns the original order. After a page reload or uncertain response, refresh My orders before starting a new selection. API clients should reuse the same 32 lowercase hex characters in `Idempotency-Key` for a retry. Reuse with different data fails. Clients omitting this header retain the old v1 behavior.
3. Payment testing is disabled by default. Never enter card details on AutoForge. After separate test authorization, use the hosted test checkout and refresh the order. Only independently verified test receipts qualify for automatic delivery. A browser redirect cannot release a file.
4. On the staff listener, sign in as owner and open **Automatic delivery settings**. Each offer defaults to manual approval. Review the existing ready queue, recipient identities and ticket history before enabling any offer. The change applies to eligible existing orders too. Require manual approval to turn it back off. Keep all switches off for any unapproved business activity.
5. Refresh My orders and choose Download once. The buyer must be signed in. At redemption the server locks the order, checks the approved offer, customer, first completed attempt, checkout provider, verified amount and currency, holds, quality and artifact digest. Redemption and the audit event commit together. No automatic grant is stored. A retry, reopened order, earlier grant, support history or unsupported receipt requires staff review. A security incident holds the customer's orders. A dispute or sensitive issue holds that order. Urgent holds invalidate outstanding grants. Resolve tickets after review and issue fresh manual grants as appropriate. Reopening never regenerates the file.
6. Monitor worker health, ticket severity and provider exceptions. Test emergency pause and recovery before accepting any traffic. A restore clears automatic approvals and disables accounts. Inspect the restored queue and re-enroll the owner before resuming. Automated delivery requires new approval.
7. The optional Growth desk at /store in [Growth onboarding](growth/OWNER.md) is a separate fixed-sample rehearsal. Keep that overlay off the private customized service instance. The standalone discovery and shop demo stays on a separate disposable database. Never use its simulation routes to pay private orders.

## Operator controls and workflow

|Control|Action and effect|
|---|---|
|Emergency pause|Owner dashboard or POST /controls with JSON {"name":"paused","value":true}. Stops new orders, claim renewals, publication of results, checkout initialization, approvals and downloads. Verified receipts may still be recorded. Review pending orders before resuming with false.|
|Operating limits|Owner POST /controls with {"name":"daily_limit","value":25} for an example UTC cap. Set the approved cap before intake. The accepted range is 1 to 1000. Existing instances can have no cap. Guided setup requires a cap.|
|Payments|Off in private Compose. A separate test overlay requires explicit USD test eligibility. No live switch exists.|
|Campaigns and publication|No outbound sends, external product publishing or commercial activation in the private profile. These remain release decisions.|
|Exceptions|Inspect Production jobs, Reconciliation, Provider status and Audit. Correct the underlying problem before Retry. Reopen delivered orders only after recipient checks.|
|Monitoring|Check service health, queue, claim ownership, disk space, denied logins and support alerts. Worker health is nonzero for stale heartbeat or unresolved job failure. The dashboard shows urgent tickets. Health checks alone do not restart a hung process.|
|Security and support|Review current tickets, security events and audit records. Operator POST /resolve with a ticket ID after manual review. Immediate priority applies to financial disputes, security and sensitive requests. Other tickets escalate after 24 hours. The staff monitor probe is available. External delivery remains unconfigured.|

The worker polls once per idle second and performs local cleanup of expired sessions, grants and throttles at most once per minute. No external scheduling was created. It claims work for 120 seconds and renews every four seconds during conversion. Jobs remain retryable after process loss. An expired or replaced claimant cannot commit. A first verified result and its metadata are committed together. Recovery reissues access to those bytes without conversion. CPU, file, descriptor and address-space limits apply to child processes. The worker has no Docker network, an ephemeral temporary filesystem and process-group cleanup. Conversion allows local Unix IPC only. The child still shares the worker's filesystem permissions. Accept only trusted templates and validated fields. Do not allow uploads.

### Private API walkthrough

Send JSON to POST /login with login, password and code when enrolled. Use the returned session as an Authorization Bearer token, never in URLs. Sessions expire after 900 seconds, rotate on login and are revoked by POST /logout. Login throttling uses the trusted peer and login name. Use different accounts to check cross-customer denial.

1. As a customer submit POST /orders with X-Kind product or service, X-Offer set to a reviewed ID, and optional X-Format. Supply an empty body for pricing-v1. For services supply the closed JSON fields documented in production/README.md. Use synthetic data only. XLSX applies to pricing-v1 and planner-v1. DOCX applies to brief-v1 and billing-v1. PDF and ZIP work for all four. Lowercase extension names are required. Omit X-Format for the original editable format.
2. GET /my-orders shows only the caller's orders. POST /support accepts id and a supported topic such as Download failure. Use the private test payment path only after authorization. The disposable test script injects its own receipt in an isolated volume. The private API has no simulation endpoint.
3. For manual delivery after verified payment and quality checks, an operator approves the order and passes the ten-minute grant to the verified recipient through an authorized secure channel. GET /download/ORDER_ID requires both the customer's own session and the X-Grant header. The response carries X-Artifact-SHA256. Interrupted downloads require operator review and Reopen. The private storefront uses this API. For eligible automatic orders POST /download/ORDER_ID with the customer session instead. The response is single-use in either case.

## Payments and Nigerian merchant checks

The owner selected USD and Paystack. Merchant review is pending. Use the existing USD catalogue without conversion. Pricing, planner, brief and billing remain USD 7, 12, 9 and 6 respectively. Values sent to the provider are 700, 1200, 900 and 600 cents. No NGN price list has been invented.

The [Paystack OpenAPI source](https://github.com/PaystackOSS/openapi/blob/e12cea91b1c122a147d9af60b44e093348906dc7/dist/paystack.yaml) documents bearer credentials, initialization fields, currency subunits, the USD currency option and transaction verification. The [official PHP event handler](https://github.com/PaystackOSS/paystack-php/blob/9b107607323d13d2fde48cea7a753dd2a5bbf58b/src/Paystack/Event.php) verifies X-Paystack-Signature using HMAC-SHA512 over the raw body. Direct support and documentation pages were unavailable from the build network. API currency support does not establish eligibility for this merchant.

Before enabling test transport, verify current Nigerian business registration and identity requirements, permitted product category, settlement account, USD acceptance and settlement eligibility, cross-border restrictions, charges, disputes and refunds directly with Paystack. No account was inspected. Keep the test overlay off until every gate below is satisfied. Never configure a live key. The default local endpoint cannot receive public provider callbacks. Approve an isolated test forwarding route separately.

POST /checkout takes the customer's pending order id and email. Server-side initialization reserves the reference before sending. Uncertain responses require reconciliation, never a blind duplicate initialization. POST /paystack-test authenticates raw events, verifies success with the provider and checks reference, test domain, amount, currency and prior processing. Staff POST /reconcile accepts id. A mismatched or unresolved payment requires review. No live refunds or chargeback automation.

### Nigerian merchant and pricing gates

The owner supplied the following [business categories](https://support.paystack.com/en/articles/2123970), [eligibility](https://support.paystack.com/en/articles/2128898), [activation](https://support.paystack.com/en/articles/2130690), [business requirements](https://support.paystack.com/en/articles/2130306), [payment verification](https://paystack.com/docs/payments/verify-payments/) and [settlement](https://support.paystack.com/en/articles/2129922) references. The owner's research identifies Starter and Registered businesses in Nigeria. Starter requirements include identity verification, BVN, matching personal bank details and business owner information. Nigerian USD payouts require a Zenith Bank USD domiciliary account under the supplied guidance. Verify current terms and the specific merchant account with Paystack. Never enter identity or banking documents in this application.

**Current decision on 25 December 2026** — Leave the base private profile unchanged. NGN test and pricing overlays are dormant compatibility files. The private server rejects them. Merchant approval, USD acceptance and settlement remain unverified. There is no live switch.

For a future private provider test, first obtain merchant approval, specific USD eligibility and the owner's separate authorization for a time window. The operator attests to these facts locally. The software cannot verify their truth with Paystack. Use a synchronized trusted host clock. No secrets belong in chat, command arguments, Git, screenshots or tickets.

1. From the reviewed folder use a trusted terminal. Check that FORGE_SECRETS from OWNER.md is a private directory outside every repository on encrypted storage. Keep existing TLS and MFA files. There must be no paystack.test or paystack.approval there. Use Python 3.12 on Linux.
2. Run `python3 merchant.py "$FORGE_SECRETS" --hours 1` only for that approved test. Confirm all three prompts and enter the test secret at the hidden prompt. Stop if input is visible. The tool creates two exclusive files, mode 0600. It rejects live keys. The approval binds a single test key to a USD test window up to 24 hours. No connection is made. Restrict write access to the trusted host operator. Grant only the mapped API UID 10001 read access. For Linux ACLs, grant read to that mapped host user on each file only and keep other users out. Never make the files world-readable.
3. Validate using `docker compose -f compose.private.yaml -f deploy/paystack-test.yaml config --quiet`. During the approved window only, replace config --quiet with `up -d --wait --force-recreate`. Sign in on the staff listener as owner. In **Paystack · USD payment settings**, confirm that the timed approval is present. Checkout still starts disabled for a new policy. Only during the separately authorized window, select **Allow authorized USD test window** and confirm the prompt. Verify that the customer catalogue offers USD alone. Changing the approval file requires another owner decision. A missing, modified or expired approval disables checkout. In-flight requests may finish. Never send real customer data. The webhook needs its own separately approved route.
4. To revoke, select **Close test window** in the owner panel, stop the private stack, then recreate it using only `docker compose -f compose.private.yaml up -d --wait --force-recreate`. Confirm Paystack shows Disabled. Retire both test files from the mount directory and revoke the test key in the provider dashboard as appropriate. Replacing a bind-mounted host file may leave an old inode mounted until recreation. Do not rely on file replacement for emergency revocation.
5. Check Payment review for mismatched ledger records and reservations still initializing after 15 minutes. Preserve the order reference, keep delivery on hold and reconcile only during an authorized window. Never retry initialization blindly. Update the mTLS probe alongside the server.

### Payment exception runbook

The production integration is staged offline. PaystackUSD prepares server-priced USD initialization data and checks independent lookup responses against live-domain fixtures. The live verification entry point refuses execution. The ledger rejects live receipt identifiers. There is no live key reader, registered live callback, live checkout or money-moving refund call in this release. Activation needs a separate implementation review and release. Never substitute a live key for a test key.

1. During an authorized test only, a pending order with an uncertain checkout result retains the reference. Select **Verify payment** against that pending order. A lookup must return the matching successful test transaction, currency, reference and integer cents. A signed success callback must agree with the lookup, including the transaction ID. Exact replays do not create a second job. A redirect or customer screenshot is insufficient.
2. A signed refund.* or charge.dispute.* notice is a reason to hold delivery. A matching checkout loses outstanding grants and stops new production claims. A job already running can finish locally. Downloads stay blocked. An unmatchable notice pauses intake and blocks delivery globally, even after a simple resume. The application stores a digest, topic, timestamp and matching order where available. The digest deduplicates equivalent JSON. Distinct updates remain separate cases.
3. Check **Payment cases**, **Payment review** and the provider dashboard. Confirm the transaction ID and original order reference, amount, USD currency, refund amount, dispute reason, evidence deadline and latest status. Keep evidence in a controlled private system. Never upload identity documents here. A customer support ticket is separate from a provider case. Handle both. If matching is uncertain, leave the case open and keep operations paused.
4. The owner alone records a decision in **Paystack · USD payment settings**. Enter **refunded** for a verified refund or **lost** for a lost dispute. Both keep the entire order withheld, including partial refunds pending manual arrangements. Enter **cleared** only after confirmation no refund remains due or a dispute is won. Processed refunds cannot be cleared. A cleared order still needs manual delivery review. For an unmatched notice supply the verified order ID or choose **unrelated** only with proof it belongs outside this application. Every decision is audited and final in the interface. Never guess. Review every linked notice and resume separately.
5. Recording a decision neither sends funds nor submits evidence. Refund execution, dispute response, chargeback deadlines and settlement reconciliation remain with the authorized merchant in Paystack. No such operations are authorized in this rehearsal. Confirm actual payload shapes, timing and retries with the provider in a separately approved test. No software can recall a previously downloaded file.

## Encrypted recovery

Stop all writers. Set BACKUP_KEY_FILE to an external, protected file containing 32 random bytes encoded as 64 hex characters. Use an encrypted local workspace or private temporary filesystem with enough free space. Work on the actual volume using the matching application revision. Never use the MFA key as a backup key.

```sh
python vault.py backup /data/state.db /backup/release.afb
python vault.py restore /backup/release.afb /data/rehearsal.db
```

The streaming AES-256-GCM archive must authenticate before SQLite opens the recovered database. Outputs must be new paths. Check foreign keys, artifact hashes, bindings and outstanding receipts. Restoration expires leases and grants, clears sessions, disables accounts and pauses the encrypted restore. Verify the owner independently and use python access.py recover LOGIN to set fresh credentials for a disabled account while retaining its original ID and order ownership. Recover customers only after identity checks. Reconcile identities before resuming. Preserve the original volume and matching image pair. For rollback stop writers and switch all services back to the matching previous images and volume together. Reconcile any payments recorded since the snapshot. Store independent encrypted copies off-host and run regular restoration drills. Use maintenance.py purge only with an approved retention cutoff. No automatic destruction or off-site transfer is enabled.

## Zero-additional-budget hosting

|Option|Assessment|
|---|---|
|Existing private Linux host|Recommended for private operation if already available. Requires persistent local disk, backups, sufficient CPU and RAM for the worker, a trusted certificate and a responsible operator. Electricity, connectivity, maintenance and storage still have costs.|
|[Cloudflare Pages free tier](https://developers.cloudflare.com/pages/platform/limits/)|One concurrent build and 500 builds per month in the reviewed documentation. Suitable only for static assets here. It cannot host this long-running Docker worker and local SQLite volume.|
|[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)|GitHub excludes using Pages as free hosting for online businesses and e-commerce. Unsuitable for this application.|

No zero-cost public production host was verified. Domain renewal, redundant storage, monitoring, availability and payment fees must be budgeted or supplied by existing approved infrastructure. No trial, paid service or public deployment was activated.

## Verification and release gates

- [x] Synthetic checkout, durable retries, authorization, backup authentication and disabled-account recovery tested locally.
- [x] Desktop and mobile Chromium sandbox journeys for all four offers. Offline worker delivered XLSX, DOCX, PDF and ZIP and recovered the original bytes.
- [x] Encrypted Compose recovery drill passed with old credentials disabled, grants revoked and two authorized downloads after recovery.
- [x] Disposable private Compose with test certificates checked staff certificate enforcement, TOTP, pause, customer isolation, XLSX delivery, grant replay denial and logout.
- [ ] Verify container CPU, memory and process enforcement on the intended host. This rootless test host lacks full cgroup enforcement. Rehearse full-volume restore and rollback there and verify external alerts.
- [ ] Review the final merged commit, complete OS image scans and independent security review, configure trusted certificates and approve identity, support, retention and recovery procedures.
- [ ] Confirm Nigerian merchant eligibility and run authorized provider tests including callbacks and reconciliation. All recorded payment tests use synthetic data.
- [ ] Obtain separate owner authorization before any public deployment, campaign, catalogue publication or live payment work.

## Repeat the extended verification

Use the matching worker image built above. This command runs without network, builds fresh synthetic review bundles, verifies the generated checksums and runs the optional tests. Allow time for the real 120-second lease to expire. Keep the owner archive separate. This rehearsal cannot attest to the contents of a different archive.

```sh
docker run --rm --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m \
  -e AUTOFORGE_EXPORT_TESTS=1 -e AUTOFORGE_REAL_LEASE=1 \
  -e AUTOFORGE_REVIEW_DIR=/tmp/reviews autoforge-worker:local \
  sh -ec 'python -m production.review /tmp/reviews && python -m unittest -v test_bundle_review test_production_delivery.Delivery.test_commercial_restart test_production_exports.OfficeRoundTrip test_production_exports.ExportChecks.test_review_bundles'
```

Run browser exercises sequentially with loopback ports free. The private journey uses a fake transport in an isolated process. The standard storefront exercise in checks/storefront.py uses the shop, serve and worker commands on a separate disposable sandbox database with the same revision. Confirm that a disabled payment mode never offers checkout. Keep API and worker on the same image pair, review logs for failed jobs, and test staff incident response and off-host backup recovery before approving any public service.
