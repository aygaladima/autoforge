# Owner onboarding for the private customer studio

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

Follow RELEASE.md to enroll one owner, individual operators, read-only viewers and test buyers. No public registration. Use synthetic service data. Check the four USD proposals and the [format table](MONTH_ONE.md). Select the template, checkout currency and one file format. Fill every required field, including all six item names for a planner. For billing enter unit price in minor units. For example 1275 represents USD 12.75. Document currency is separate from the template price. Check the confirmation and verify exactly one pending order in My orders.

The same form retries with the same request key. A new selection or reload generates another key. After any uncertain response refresh My orders first. Never submit a second order just to investigate. Report mismatches to staff. Sign out after use.

## 3. Keep payment and delivery controls separate

Leave both Paystack test overlays and NGN price overrides absent. The default site shows payment testing disabled. There is no live checkout. After separate test approval, use [currency and provider setup](../RELEASE.md) and [account restrictions](CONNECTIONS.md). Never enter a card on AutoForge. A hosted redirect alone cannot release a file. Check verified amount, reference, currency, provider and replay status. Reconcile uncertain requests before retrying.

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
