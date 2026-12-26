# Owner onboarding for the private customer studio

See [independent acquisition operations](PHASE8.md) for the scheduler, pre-launch pages, approval queue, dashboard and recovery.

For acquisition setup, weekly controls, channel instructions and 30-day measurement, start with [Phase 7](PHASE7.md).
## Owner configuration of 25 December 2026

USD is the primary currency. Paystack is the selected processor and merchant review is pending. Retain 700, 1200, 900 and 600 cents for pricing, personalized planner, brief and billing respectively. No currency conversion, NGN price file, payment credentials, test overlay, paid tools or public listener. A currency printed inside the workbook does not change checkout. Additional spending is USD 0.

From a trusted release directory run `python -m growth.desk check`. The command verifies this process's catalogue and rejects Paystack test flags, Paystack key and approval file bindings, NGN prices or a Stripe test secret. It does not inspect another host or establish provider approval. Repeat inside the actual API container using `docker compose -f compose.private.yaml exec -T api python -m growth.desk check`. Use only compose.private.yaml in the current profile. Keep the worker offline. If a check fails, stop intake and review the selected configuration. Do not bypass the guard to run marketing.

Never put a credential in chat, source control, a shell argument or an incident report. Use the host's secret store and the protected file mounts in RELEASE.md. Only after all approvals, the interactive merchant tool can bind a hidden test key to a 1–24 hour USD window. Missing, expired or mismatched approval disables transport. Use interactive local prompts for account enrolment. Merchant approval alone changes nothing. A separately approved provider test requires confirmed USD eligibility and a test-only key in the external protected mount. Only an independently reviewed commercial implementation and new owner authorization could allow live processing. No live switch is provided.

## Run the local commercial workflow

Use the project root with Python 3.12. The private handover includes a Linux x86-64 wheel directory for installation with `python -m pip install --no-index --find-links=../wheels --require-hashes -r requirements-linux-amd64.lock` in a fresh virtual environment. Keep the operator register outside the checkout and separate from the Core database. See [controls](CONTROLS.md) for first initialization, approval, consent rehearsal and global stop. Keep the register stopped unless conducting a synthetic rehearsal.

- Run `python -m growth.intake < growth/notices.json` for synthetic full-snapshot intake. A later cancellation removes the match. Stale revisions cannot resurrect it. Equal timestamps with different matches reject the batch. Missing notices remain unchanged. Pauses suppress review output while allowing cancellation updates. Use only minimized permission-cleared snapshots after authorization for any other source. The optional contracts-finder label identifies declared provenance only. No source is polled and no bid is submitted.
- Run `python -m growth.desk campaigns` manually for a weekly pass. It consumes the same Lagos slots as calendar_review due. Choose one command per slot. Only globally enabled, approved and due offers produce suggestions. Only confirmed synthetic identities with the correct purpose can receive a local review draft. Withdrawals and pauses are checked again at draft creation. There is no delivery transport. Do not install a timer. Inspect `python -m growth.outreach review` privately. The calendar slot, draft changes and audit decisions commit together. After interruption check the register and retry the same command in the same slot. A failed transaction rolls back, and a committed slot cannot duplicate drafts. Stop the register after review.
- Run `python -m growth.desk triage` with DB pointing to the private test database. Inside the private API use `docker compose -f compose.private.yaml exec -T api python -m growth.desk triage`. Read-only access returns aggregate pending orders, matched Paystack test cents, fulfilment status, anomalies and unresolved support priorities. Exit 2 requires operator review. Exit 1 means configuration or storage failure. Exit 0 means no flagged condition in this snapshot. Inspect normal tickets too. Treat missing IDs, unexplained amounts, unexpected currencies and simulation records as reconciliation issues. Resolve through the authenticated staff interface. No report proves real sales or settlement.


## 1. Prepare the right site

Use [Core release instructions](../RELEASE.md) for the approved revision, matching API and conversion worker images, private certificates, encrypted volumes, external secrets and recovery. The standard customer entry is `https://HOST:8443/`. Staff use `https://HOST:9443/admin` with a client certificate, password and authenticator code. Keep both listeners private. The standard site needs no asset build. Leave growth/customer.yaml off. Its /store desk is a separate fixed-sample test only. The HTTP shop on 8090 uses a disposable database for discovery and simulated purchases. Never connect it to customer accounts or private storage.

From the root with Python 3.12, root requirements, Chromium and Playwright, use disposable checks only. Leave port 8080 free. Build the images in RELEASE.md first for the last two checks. The non-secret deploy/nginx.conf must be readable by container UID 10001. A mode-600 checkout prevented startup here. Stage a copy at mode 644 as described in RELEASE.md. Do not relax access to keys.

```sh
python -m unittest discover -v
python checks/customer.py
python -m growth.acceptance
python -m growth.journey
python -m growth.acceptance --all-formats
python checks/private.py
```

The acceptance matrix uses synthetic checkout responses and a separate worker. The full version mounts only disposable order data into a local network-disabled worker. The TLS check uses a separate temporary Compose project. Stop if the selected format, order ownership, digest or amount differs. Pause Core, preserve evidence and roll back both images together after review. Never use an HTTP fallback on the intended host.

## 2. Provision and rehearse

Follow [private owner setup](../OWNER.md) to enroll the first owner, select available offers and assign individual operator, viewer and test buyer accounts. Setup pauses intake. Review the settings before resuming. No public registration. Use synthetic service data. Check the nine USD prices and the [format table](MONTH_ONE.md). Select the template, checkout currency and one file format. Fill every required field, including all six item names for a planner. For billing enter unit price in minor units. For example 1275 represents USD 12.75. Document currency is separate from the template price. Check the confirmation and verify exactly one pending order in My orders.

The same form retries with the same request key. A new selection or reload generates another key. After any uncertain response refresh My orders first. Never submit a second order just to investigate. Report mismatches to staff. Sign out after use.

## 3. Keep payment and delivery controls separate

Leave the Paystack test overlay absent. The private server refuses NGN test and price settings. The default site shows payment testing disabled. There is no live checkout. After separate test approval, use [currency and provider setup](../RELEASE.md) and [account restrictions](CONNECTIONS.md). Never enter a card on AutoForge. A hosted redirect alone cannot release a file. Check verified amount, reference, currency, provider and replay status. Reconcile uncertain requests before retrying.

Automatic delivery defaults off for each offer. Owner approval also affects eligible existing orders. Inspect the queue before changing a switch. For approved tests, independently verified receipts allow the worker to produce the chosen file. Refresh My orders. Eligible customers choose Download once. Otherwise staff verify ownership, ticket history, quality and redemption state before issuing a short-lived manual grant through a protected channel. Never share grants in tickets or URLs. An interrupted or failed integrity check can consume access. Reopening reuses the stored artifact. Restoration requires account recovery and fresh policy approval.

## 4. Support, incidents and rollback

Open Request support beside the affected order and select a reason. Confirm receipt in the studio. Operators inspect the dashboard and audit by order. No external alert or automatic reply is sent. Check at opening, during coverage and before handoff. Assign an on-call owner before launch.

- A security incident holds all orders of that buyer. A sensitive issue or dispute holds the affected order. These revoke relevant grants immediately. Pause intake for suspected systemic faults. Preserve evidence, isolate affected accounts and escalate financial decisions to the owner.
- Normal requests escalate after 24 hours through worker housekeeping. Check worker health. Priority escalation alone does not impose a security hold. Do not wait for the timer for an urgent case.
- Resolve a ticket only after the remedy is documented. Support history requires manual delivery review even after closure. Test recovery on disposable data. Core emergency pause blocks ordering, approvals and downloads. A marketing stop is separate. Review pending receipts and customer impact before resuming.

## 5. Review acquisition and reporting

Follow [CONTROLS.md](CONTROLS.md) to initialize a private register. Keep it stopped by default. For a rehearsal approve one campaign, start locally, exercise withdrawal, then run `python -m growth.outreach stop`. No email transport, publication, paid placement or automatic prospect contact exists.

- Run `python -m growth.workflow inbound` to generate editorial drafts. Guides and calculators work offline. Search engines cannot discover a private noindex demo.
- Run `python -m growth.research < growth/notices.json` for synthetic screening. The parser also supports permission-cleared Contracts Finder OCDS exports. There is no polling or bidding.
- The search review command works on a minimized operator-provided [Search Console Search Analytics response](https://developers.google.com/webmaster-tools/v1/searchanalytics/query). Use only synthetic fixtures in this phase. Future access needs a verified property, permission to view its performance and read-only scope webmasters.readonly. No OAuth credentials enter this application. Export one complete calendar month with only the page dimension and exact approved guide URLs. Remove unrelated rows, queries and identifiers upstream. Supply the HTTPS origin and month, for example `python -m growth.search_review https://example.invalid 2026-12 < pages.json`. The register must be initialized and the relevant campaign enabled. Review prints existing title and description candidates in descending impression order, records decisions and suppresses repeated origin/month/page combinations. Save the first output privately. Correct invalid exports before retrying. Stop cancels future processing but cannot recall printed output. Source and month are operator declarations. Never infer individual visits, sales or demand from these counts.
- Use growth.monitor only on the demo DB. Use the restricted staff dashboard for private orders, payment references, worker health, tickets and receipts. Reconcile against the provider ledger before reporting real income. Never combine test and actual records. No verified real acquisition or revenue is claimed.

See [the first 30 days](MONTH_ONE.md) for launch gates and [calendar controls](CONTROLS.md) for manually triggered weekly reviews.
