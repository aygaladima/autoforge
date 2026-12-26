# Growth sandbox

See [independent acquisition operations](PHASE8.md) for the scheduler, pre-launch pages, approval queue, dashboard and recovery.

**Current guide** — [Phase 7 commercial operations](PHASE7.md) supersedes the earlier offer counts and launch procedures below.

See [owner onboarding](OWNER.md) for the separate private customer site, test boundaries and source review.
Run from the repository root with the foundation dependencies. Run `python -m unittest discover -v` before integration. Single trusted operator and synthetic fixtures only. Use [OPERATIONS.md](../OPERATIONS.md) for integrated API, shop and worker processes. The standalone CLI below is disposable. See [Phase 3 controls](CONTROLS.md) for the operator commands.

## Agent 1 interface

Use `growth.adapter.Growth()` or `sample()` for the v1 mock catalogue. Call add(kind, offer) once per typed ID. Resolve using offer(kind, offer_id). Inputs are flat v1 objects with printable, trimmed strings and positive SQLite integer prices. Use draft(record) for a new marketing_campaign. Only trusted local code may call transition(id, "approved") or revoke with transition(id, "draft"). Never expose these methods over HTTP. Approval only enables local simulation. Invalid input raises ValueError. Fix the record before retrying. Use a new campaign ID for a different offer.

Use record(event_id, action, kind, offer_id, source, campaign) with opaque synthetic event IDs. Identical retries return False. Conflicts fail. Reserve campaign IDs for previews. Read events and history for diagnostics. Use checkout(store, kind, offer_id) only on a fresh private core Store. Core simulate owns the order, receipt and amount. No shared DB migrations. Use report(store) with that same store. It joins only linked orders to Core dashboard receipts, counts events rather than unique visitors, and divides paid orders by attempts. No attempts yields null. All amounts are simulated by currency. No actual revenue, costs, disputes or refunds are inferred.

## Run and verify

```sh
python -m unittest discover -v
python -m growth.workflow demo
python -m growth.workflow inbound
python -m growth.research < growth/notices.json
python -m growth.workflow research < growth/research.json
python -m growth.workflow sitemap
python -m growth.web
```

Open http://127.0.0.1:8090 on the same private machine. Use the exact address for Host checks. Try the calculator, planner selection, checkout review, My order and Download file. Use `python -m growth.web --fixtures-only` for the original Guide and Review experience. In a new private session save a Review brief and try service checkout. One order per session. Select Support for fixed answers, feedback and escalation. Ctrl+C stops the process and prints the demo report and local queue. Keep terminal output private. Shutdown discards the in-memory database, grants, choices, session state and review queue. Restart to reset. Clear the browser cookie or start a new private session to test another order. No TLS or public deployment. Never proxy this demo to the internet. No administrative routes, external resources, real identities or outbound channels.

For optional browser validation install Playwright with Chromium in a development environment only. Run `python -m growth.browser`. The application itself needs only the repository dependencies.

### Joint check with Agent 2

Use `from growth import growth` and `Store(path, growth=growth)` in Agent 1's integration tests. The callback accepts the read-only mocks and returns independent lists, retaining p1. Agent 1 owns any selection in app.py, worker configuration and Dockerfile. The integrated image includes growth and production. Both product and service use Core simulate. The Review brief is linked locally, without changing the sample text produced by Core.

PRs #3 and #4 are merged. Standard discovery includes the combined checks. Run this subset for integration review. The explicit production-demo flag is retained for existing scripts. It exercises synthetic templates only.

```sh
python -m unittest test_production growth.check_listings -v
python -m growth.browser --production-demo
python -m growth.web --production-demo
```

Agent 2 supplies catalog, examples, validate and make_production. Fixed choices modify a copy of synthetic fields before checkout. Bind each brief to the Core order, synthetic customer and typed offer before running the in-process worker. The private server serializes requests. Never share this volatile binding approach with an independent worker. The integrated deployment uses Core’s persistent snapshot instead. New catalogue IDs require a copy and format review. Restore the reviewed production package if template assets are missing.

### Controls and recovery

* Manual demo invocation prepares one local campaign preview, records a synthetic view, simulates checkout, verifies delivery and revokes approval. No external activation, scheduling, publishing, recipient or subscription. No consent to contact anyone is assumed. Ctrl+C or a transition to draft stops the exercise. An invalid reference or state fails closed. No automatic dispatch retries. Fix inputs and rerun in a fresh process. Output includes activity, event IDs, UTC timestamps and receipt totals. No network dependencies.
* The manual research command validates one local JSON batch up to 65,536 characters, rejects duplicate IDs, separates observations from estimates and returns an owner review queue. Use synthetic sources only. No harvesting, communications or external lookups. The sitemap command emits loopback XML for review only. Pages stay noindex. The calculator rounds fixed costs divided by positive unit contribution up to a whole sale. Each offer tracks its last direct, guide or calculator view in the session. The selection pins its source at review. Source hints are unverified and never change prices. Estimates never enter receipts.
* Form actions require a rotating session token, bounded fields and allowed choices. Caps are 100 sessions per run and 200 requests per session. Reload forms after a stale token. For checkout errors inspect My order before retrying. Core attempts production at most three times in this demo. Escalate failed jobs and interrupted downloads to the operator. Restart for a new synthetic run. Download grants are consumed even if a transfer disconnects. Use a private machine with no unrelated local apps sharing cookies.
* Support answers are limited to fixture facts in support.py. Fixed escalation choices enter the local operator queue. Review that queue at shutdown. There is no persistent ticket delivery or automatic financial or legal response. Agent 1 and the owner must approve customer-facing copy and privacy, retention and refund policies before any launch.

## Integrated worker and recovery

Use the same absolute DB path and reviewed code in each private process as described in [OPERATIONS.md](../OPERATIONS.md). The app.py shop entry point uses integration.application with combined_growth. Core commits the validated requirements with the order at final confirmation. The separate worker claims the job and reloads the binding without any request fields being supplied again. Never call the standalone worker or attach a custom producer in this path.

The shop checks the hash of its random session ID against the order customer before showing status or issuing a download. The 30-minute browser session and one-time grant are separate controls. A revoked, expired or mismatched session cannot recover the order. An interrupted transfer requires operator verification. The session-to-order mapping commits after order creation. If a crash occurs between these transactions, check Core before recreating the order. This gap requires an Agent 1 recovery decision.

Use `python -m growth.journey` with Playwright and Chromium for an isolated discovery, preview, service, checkout, independent worker, download and escalation check. `python -m unittest growth.test_durable_checkout -v` exercises worker exits and fresh processes using a shortened first lease clock. The server and worker use disposable test databases.

## Phase 2 workflow guide

All commands above run offline in a private shell. The default storefront includes nine commercial pages plus the legacy Guide and Review demonstrations. The four template pages now require review and confirmation. Only the reviewed choice, source and token are held in session. The confirmation accepts no amount, offer or status fields. Charges and receipts always come from Core simulation. A stale form must be reloaded. One order is permitted per browser session.

### Inbound acquisition and preferences

* Run `python -m growth.workflow inbound` for nine editorial previews. The only trigger is a manual invocation. One preview per fixed guide per run, no automatic retries. The local campaign briefly enters the v1 approved simulation state and returns to draft even on preview failure. Inspect stdout for history, review status and event totals. A new run is a fresh simulation. No contacts, publication, schedules, visits or receipts are created by this command. The separate demo command includes a synthetic purchase.
* In the private storefront, open Guides and follow a worked example to a related offer. The sitemap lists the combined demo pages, including the original fixtures. It deliberately excludes checkout, orders and preferences. Never submit this loopback sitemap to a search engine. All pages remain noindex.
* Preferences starts off. Explicit consent reveals a worked pricing recommendation on that page only. Repeated choices do not duplicate the timestamped purpose record. Withdrawal hides the tip immediately. Nothing in this flow authorizes email, tracking outside this session or outreach. Close the server to erase preferences. Stop the manual commands with Ctrl+C.
* The shutdown report separates receipt counts by source, payment attempts without a receipt and paid order states. A delivered file, an order awaiting recovery and a ready file each count at most once as a receipt. Counts reflect a point-in-time Core dashboard. No metrics represent real customers. Review urgent security and sensitive tickets first. Order status is displayed on demand, with no external notifications.

### Opportunity research

Run `python -m growth.research < growth/notices.json` with the synthetic example. The parser supports a local Open Contracting Data Standard release package. A potential future source is the [UK Contracts Finder public data service](https://www.contractsfinder.service.gov.uk/). Use the [OCDS release reference](https://standard.open-contracting.org/latest/en/schema/reference/) to check fields. No external feed has been connected or tested. Keep real imports disabled under sandbox rules.

For an authorized future review, check licensing, permitted reuse, publication scope, redaction and current notice status first. Supply only a minimized, permission-cleared UTF-8 export via stdin with `--source contracts-finder`. The label identifies operator-declared provenance. It does not verify authenticity. Reject private data before intake. The command reads at most 1 MiB plus one guard byte, accepts up to 500 releases, selects the latest timestamp per OCID in that batch and screens only active tenders. It does not merge partial notices or infer current eligibility. Check missing updates, cancellations and deadlines at the source. Only controlled phrases and identifiers survive matching. One candidate per OCID and offer is returned per run. Keep the stable candidate IDs when comparing batches. No raw description, contact or bid is emitted. Invalid input stops processing. Correct the export before a manual retry.

A match is an unverified lead for manual review. Verify the buyer problem, competing solutions and acquisition cost independently. Catalogue prices are hypotheses. Use `growth/research.json` for a structured follow-up record that distinguishes evidence from estimates. Do not submit a proposal or contact anyone.
