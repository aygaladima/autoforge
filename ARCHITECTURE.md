# AutoForge architecture

## Phase 8

The optional native A1 profile reuses the RC1 private API, one isolated worker and loopback TLS gateway. Host systemd units supervise the stack and run a separate networkless acquisition job. No second order queue. Registered payment verifiers are selected by server code. Unknown providers and Bachs fail closed. See [OCI-A1.md](OCI-A1.md).

## RC1 baseline

The integrated main at ba61acd includes the nine-offer portfolio and storefront. Earlier handoff notes below describe how the contracts evolved. The current worker accepts the reviewed binary envelopes and workbook ZIPs. Paystack live transport and signed event handling are implemented behind a closed credential source. No supported setting unlocks it. The only release decision record is [ACCEPTANCE.md](ACCEPTANCE.md).

One Python application owns SQLite transactions and a durable job queue. Growth submits offers and campaigns. Core resolves prices from the catalog, creates pending orders and accepts only verified provider events matching order, amount and currency. Production consumes queued jobs and returns a deliverable. Core checks quality before granting scoped download access. Only core writes payment and audit records.

Each contracts/v1/*.json file defines one JSON object. mocks.json provides a linked sample set keyed by entity name. IDs are opaque, amounts are integer minor units, currencies are uppercase ISO codes. Resolve offer_id using kind. Validate foreign keys and state transitions in the consuming application. Use synthetic customer references only. Add incompatible formats under a new version. To recover a broken contract consumer pin the prior reviewed revision and rerun tests before upgrading.

## Adapter handoff for Agents 2 and 3

Use Python callables injected with Store(path, growth=..., production=...). See test_integration.py for a working pair. The application defaults to adapters.py sandbox fixtures. Keep contracts/v1 unchanged. No external side effects or network calls inside the SQLite transaction.

* Agent 3 implements growth(samples). Return a dictionary with product, service and marketing_campaign lists of v1 objects. Treat samples as read-only. Each (kind, id) must be unique. Campaign references must resolve. Keep product p1 available for the legacy demo. Use ASCII header-safe IDs in this demo. No campaigns are sent.
* Agent 2 implements production(job, order). Both arguments are v1 dictionaries. Return a pair of v1 deliverable metadata and UTF-8 bytes of at most 65536 bytes containing the order ID as a whitespace-delimited word. Require passed quality and matching production_job_id. A repeated job ID must yield a consistent result with no additional side effects. Failures enter bounded retry. This sandbox check covers format and identity only. Domain quality assurance remains with Agent 2.
* Agent 1 wires reviewed adapters into the API and worker together. Keep both processes on the same revision. External workers will need leases and separate artifact storage before remote production can be enabled.

## Phase 2 integration contract

The older UTF-8 contract above is preserved for two-item callback results. The deployed entry point is integration.application(path). All services use the same source revision. The private worker image extends the matching API build with the offline converter. Catalogue source is growth.listings.combined_growth. Customer-facing examples use Agent 3's explicitly labelled synthetic choices. They never fill missing fields on the authenticated service API. Agent 2's production.make_production checks the reviewed content. A worker obtains a 120-second exclusive claim, releases the database write lock for generation, then commits only if it still owns that claim. Keep production free of external side effects.

For a customized pending order use authenticated POST /orders with X-Kind service, X-Offer set to a versioned service ID and raw UTF-8 JSON matching production.requirements. The limit is 4096 bytes. Use synthetic inputs only. No customer or job identifier is accepted from the body. The private API uses the authenticated account ID. The demo API assigns an opaque reference. A shop session uses its hashed random identifier. Core commits the order and immutable snapshot together. Schema version 1 covers customer, offer, order, price, currency, reserved job ID, canonical payload and the digest of the reviewed template, rendering, validation and catalogue files. Payment checks that binding and uses the reserved job ID. Each attempt validates it again. Legacy isolated Store instances still support direct callback injection for module tests.

### Agent 2 artifact envelope

A trusted producer may return (v1_deliverable, bytes, envelope). The envelope has exactly version (integer 1), order_id, customer_id, format (lowercase extension) and mime (exact artifacts.MIME value). Trusted IDs must come from the paid order. Metadata must pass the v1 schema, quality passed, current production_job_id. The existing two-item interface still caps text at 65536 bytes and requires the order token. Commercial bytes are bounded by ARTIFACT_BYTES (8 MiB default, 64 KiB to 64 MiB inclusive). Store private SQLite BLOBs with SHA-256, size and binding. The server derives the filename and MIME from the allowed format. ZIPs allow only supported files, no nested collections, with shared entry and expansion budgets. Format checks are structural. Continue domain-specific verification before returning any artifact.

The worker passes validated inputs to production.exports.package outside the write transaction and extracts the requested format. Keep the flat files as the default until isolated converter resources, lease duration, native Office quality, template rights and final delivery copy have been approved together. Never expose converter output paths or enable customer uploads.

### Agent 3 storefront

Use the integrated shop command for independent workers. Its checkout passes validated fields and the server's customer identity into Growth.checkout. It never sets Store.production or ticks the queue inline. Review creates no order. Final confirmation consumes the selection token and binds the validated fields to the current session customer. The standalone growth.web demo remains disposable. The API, storefront and worker are a single application with distinct listeners and a private shared volume. See OPERATIONS.md for trust boundaries.

## Phase 4 private storefront

The private TLS edge on 8443 serves the account-based storefront at the root. The schema and file choices are read from the reviewed catalogue through GET /catalogue. Customer access uses a short-lived bearer session in page memory. No customer chooses the account or supplies an authoritative price. The optional Growth static rehearsal is isolated from the default configuration. A separate client-certificate listener on 9443 protects staff controls.

POST /orders binds the account, offer, quoted currency, format and validated requirements. A supplied Idempotency-Key identifies the submission within that account. SQLite commits the request fingerprint, snapshot and order together. Replaying exact inputs after a lost response returns the existing order. A key reused with changed inputs is rejected. The migration adds order_requests and leaves v1 contracts unchanged. Purge replaces the payload fingerprint with an empty tombstone. The private API accepts only the original USD amounts. The adapter retains separate kobo price support for compatibility tests. The private process rejects NGN overlays. A digest compatibility mapping preserves the prior template revision for the price-validator-only change.

The sole worker calls Store.work. An authorized output_format selects Store.commercial, conversion.run and production.exports.package. The same lease, renewed ownership, timeout, quality and first-artifact checks apply to every binary order. There is no second converter or database-wide bundle switch. The Growth demo supplies editable defaults only.

Automatic release is a pull by an authenticated buyer. GET /my-orders computes availability. POST /download/ID repeats the checks and consumes the ready order in a write transaction. GET with an X-Grant preserves manual approval and recovery. The two paths share artifact integrity checks and delivered status. An urgent incident invalidates grants and blocks redemption until review. Restoration clears automatic permissions. Neither release path sends email, stores public file URLs or requires an AI runtime.

## Phase 5 operating boundaries

A persistent private-v1 or demo-v1 record prevents profile switching through the CLI. A database with unowned orders cannot start the private API. The guided owner setup starts paused and records intake decisions separately from automatic delivery decisions. A hold stops intake, new test checkout and automatic release for that offer. Outstanding receipts can still be reconciled. In an incident use owner.py pause to revoke sessions, grants and automation approvals together.

The reverse proxy binds only to loopback. GET /monitor requires the trusted staff listener with client certificate validation. It exposes status flags and counts. The separate checks/monitor.py client does not initiate account sessions. A trusted external operator must arrange the route, alert receiver and polling. No scheduler or public endpoint is installed.

## Release and backup verification

Run checks/preflight.py from a clean trusted checkout after building both local images. It checks the base Compose profile and compares application file hashes from isolated containers against the release. This is a consistency check, not image attestation. The external monitor needs no backup key. Its optional archive check is limited to a regular file, the AFB1 header, size and age.

The AFB1 format and v1 contracts are unchanged. Maintenance stages SQLite copies before publishing them at a fresh path. Version zero, inconsistent file metadata, unowned artifacts and missing deliverables fail validation. An audited retention purge is allowed after delivery. The verify command uses the encrypted restore path in a private temporary directory. Its only successful output is aggregate counts and safety flags. It never enables accounts, schedules a task or resumes the queue.

## Phase 6 payment controls

The private owner can POST /payment-window with a boolean allow only on the authenticated staff path. A valid external time-limited policy must also match the stored approval digest. Emergency pause and restore clear that digest. The customer sees only the available currency. A production USD contract prepares payloads and compares offline responses. Live transport is absent and live ledger entries are blocked.

Storage adds payment_cases and its order index with CREATE IF NOT EXISTS. No existing order or v1 contract is rewritten. A verified exception notice creates a case, revokes grants and holds new claims and delivery in one write transaction. An unmatched notice also pauses intake. Existing conversions may finish but cannot be released under the hold. POST /payment-case takes case, outcome and order from an owner. Resolutions are final in the interface. An order with case history is ineligible for automatic release. Unmatched unresolved notices and open cases contribute to the payment_review alarm. See RELEASE.md for the decision procedure.
