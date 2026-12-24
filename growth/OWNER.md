# Owner onboarding · private rehearsal

## 1. Choose the environment

Keep three separate stores of data. The loopback shop on 8090 runs the guides, two calculators, samples, referral simulation and simulated checkout. The private customer site uses a separate Core database and the TLS customer listener on 8443. A third, operator-only register holds synthetic marketing permissions. Never connect the shop to private accounts, copy cookies or tokens across sites, or route the demo through a public proxy.

Use a reviewed checkout with Python 3.12 and root requirements. Run the following from the project root. Browser checks need Playwright and Chromium.

```sh
python -m unittest discover -v
python -m growth.journey
python -m growth.private_journey
export CUSTOMER_UI="$(mktemp -d)/assets"
python -m growth.private "$CUSTOMER_UI"
docker compose -f compose.private.yaml -f growth/customer.yaml config --quiet
```

Set FORGE_SECRETS per [private release instructions](../RELEASE.md) for Compose. The builder creates a new directory and derives prices, service choices and formats from the local catalogue. Review its generated nginx.conf against deploy/nginx.conf. Only three exact static paths are added on the customer listener. The overlay mounts those assets read-only. Rebuild with each release and use a new directory. Keep the previous build for rollback.

Before deployment, Agent 1 must validate the overlay with the matching images, private certificates, staff mutual TLS, restore drill and network isolation. When separately approved for a private host, add `-f growth/customer.yaml` after `-f compose.private.yaml` in the private startup command. Check /store on the private HTTPS customer listener and confirm /admin is denied there. If any check fails, stop intake, preserve the volume and restore the previous reviewed image and edge configuration. Do not expose an HTTP fallback.

## 2. Rehearse an order

Follow RELEASE.md for account enrolment. Use individual synthetic customer accounts and separate staff credentials. Sign in on /store, select a sample and check its currency, scope and file type before confirming. The desk creates a pending order through POST /orders. A product has an empty body. Services use closed example fields. Core owns customer identity, amount and currency. Refresh My orders after uncertain requests before placing anything else. The API has no client idempotency key. Escalate ambiguous results instead of resubmitting. Sign out when finished. Server sessions last 15 minutes.

The desk requests the original editable format only. A planner label never changes the USD order price. Writer totals require manual recalculation. Existing private orders can also return an approved converted artifact. The desk checks the filename type and SHA-256 before saving. No automatic staff grant, public registration, email link or multi-file promise.

## 3. Keep provider activity disabled

Leave the Paystack overlay absent and PAYSTACK_USD_TEST unset. The built desk has no active payment button. Only growth.private_journey enables a fixture button in its disposable loopback response. It calls Core POST /checkout with an invalid-domain fixture address and intercepts the provider transport locally. Verification uses the test reference, amount, currency and status. No redirect, provider contact, settlement or live webhook occurs. Pending orders on the ordinary private site stay pending without independent verification.

Before any provider pilot, verify eligibility, USD settlement, allowed products and current costs in [CONNECTIONS.md](CONNECTIONS.md). Require separate owner approval, a reviewed hosted checkout handoff, signed callback testing, reconciliation, refunds and a rollback drill. Do not convert the fixture into a live switch. Resolve uncertain references with authorized staff through Core reconciliation before retry.

## 4. Fulfilment and support

Verified receipts release work to the independent worker. Refresh to see readiness. Staff verify ownership and quality before issuing a short-lived grant from the protected staff listener. Deliver it only through an approved private channel. The desk submits X-Grant with customer authentication. Never include the grant in a URL or ticket. For an interrupted download, check redemption and artifact history before authorizing recovery. An integrity failure may consume the grant.

Choose a support topic beside the order and keep the returned reference. Check private tickets and Core audit records, prioritize security incidents, sensitive issues and disputes, and escalate financial decisions to the owner. Staff resolve a ticket only after documenting the remedy. Pause new orders in Core during incidents. Marketing stop and order pause are independent.

## 5. Review acquisition and reporting

Follow [CONTROLS.md](CONTROLS.md) to initialize a private register. Keep it stopped by default. For a rehearsal approve one campaign, start locally, exercise withdrawal, then run `python -m growth.outreach stop`. No email transport, publication, paid placement or automatic prospect contact exists.

- Run `python -m growth.workflow inbound` to generate editorial drafts. Guides and calculators work offline. Search engines cannot discover a private noindex demo.
- Run `python -m growth.research < growth/notices.json` for synthetic screening. The parser also supports permission-cleared Contracts Finder OCDS exports. There is no polling or bidding.
- The search review command works on a minimized operator-provided [Search Console Search Analytics response](https://developers.google.com/webmaster-tools/v1/searchanalytics/query). Use only synthetic fixtures in this phase. Future access needs a verified property, permission to view its performance and read-only scope webmasters.readonly. No OAuth credentials enter this application. Export one complete calendar month with only the page dimension and exact approved guide URLs. Remove unrelated rows, queries and identifiers upstream. Supply the HTTPS origin and month, for example `python -m growth.search_review https://example.invalid 2026-12 < pages.json`. The register must be initialized and the relevant campaign enabled. Review prints existing title and description candidates in descending impression order, records decisions and suppresses repeated origin/month/page combinations. Save the first output privately. Correct invalid exports before retrying. Stop cancels future processing but cannot recall printed output. Source and month are operator declarations. Never infer individual visits, sales or demand from these counts.
- Use growth.monitor only on the demo DB. Use the restricted staff dashboard for private orders, payment references, worker health, tickets and receipts. Reconcile against the provider ledger before reporting real income. Never combine test and actual records. No verified real acquisition or revenue is claimed.
