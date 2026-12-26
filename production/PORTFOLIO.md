# Phase 7 · Integrated workbook catalogue

Private review only. All five v1 products require explicit owner approval. No listing, campaign, payment or release authority follows from this PR. Prices are USD cents in [catalog.json](workbooks/catalog.json). All components are version 1.0.

|ID|USD|Buyer scope and preview|
|---|---:|---|
|cash13-v1|12|[13-week cash forecast](workbooks/cash13-v1/Preview.pdf) with weekly closing cash and reserve gaps. No daily view.|
|reorder-v1|9|[Stock and reorder planner](workbooks/reorder-v1/Preview.pdf) for 20 items. Manual counts. Excludes tax and freight.|
|followup-v1|8|[Quote and invoice follow-up](workbooks/followup-v1/Preview.pdf) for 20 records. Manual review date. No document generation or reminders.|
|collections-v1|16|Collections and cash bundle includes followup-v1 and cash13-v1.|
|operations-v1|22|Small business operations bundle includes followup-v1, reorder-v1 and cash13-v1.|

Each single includes an editable blank XLSX, worked XLSX, static example PDF, Start here.txt and Licence.txt. Bundles contain those same files under component ID folders plus a root guide. Files do not synchronize. One-business licence proposals and redistribution rights await owner review. Original AutoForge work with synthetic examples. No third-party collection or customer records included. Tested with LibreOffice Calc 26.8.3.1 on Linux. Native Microsoft Office, mobile and web editors remain unverified.

## Agent 3 interface

Use authenticated GET /catalogue for availability. Each new entry has kind product, a versioned id, title, summary, version, components (empty for singles), prices.USD, null schema and formats ["zip"]. Show bundle contents even if the components are held individually. Each SKU has its own approval. Buying a bundle issues one ZIP and no separate entitlements. Warn about overlap before purchase. Render text as text. Do not expose filesystem paths, source templates or grant tokens in listing links.

Send POST /orders with a customer session, no body, X-Kind product, X-Offer set to the exact id, X-Currency USD, X-Expected-Amount in cents and a fresh 32-character lower-case hex Idempotency-Key. Omit X-Format or send zip. Use the same key for a retry. Invalid prices, other formats, currencies or service fields must fail. Use GET /my-orders for status. POST /download/{order_id} only when automatic is true. Otherwise use the existing authenticated GET with an operator-issued single-use X-Grant. Recovery requires operator review. No sample payment endpoint or client-side success flag.

The four existing offers retain their prices and formats. billing-v1 still issues either one invoice or one quotation. The separate Growth demo is unchanged and supports flat files only. Do not add these products to its legacy COPY table. The authenticated shop uses the integrated catalogue.

## Agent 1 review

The integrated Store adds v1 contract records before catalogue validation. production.portfolio.INDEX includes both sets. The original production.INDEX, USD service revision, database schema and saved requirement bindings remain unchanged. No control row means a held workbook product on both new and upgraded databases. Only the existing authenticated owner dashboard can approve private intake and then separately opt into automatic delivery. Holding intake clears automatic approval. The initial CLI retains the four legacy prompts. Credential, provider and payment window logic is unchanged. The disconnected live Paystack contract remains limited to the legacy set.

Core persists the ZIP format before payment. The normal paid job, lease, isolated conversion child and artifact validators run on the usual worker. Assembly uses only the checked-in masters, with fixed filenames, ordering and timestamps. Both processes verify the reviewed Phase 6 SHA-256 for the selected ID. All downloaded files still require Core ownership and grant checks. The same SKU produces identical bytes across buyers. No personalized requirements are accepted.

If bytes drift or a file is missing, keep the SKU and dependent bundles held. Inspect failed jobs and compare the worker image with source. Restore the reviewed version on both processes and requeue only after verification. Retried jobs require manual review. Do not change a digest to clear an error. Use a new SKU version for changed content and retain the previous implementation for outstanding orders.

## Verification and authoring

Run from the repository root on Linux with locked application dependencies and libseccomp. Runtime delivery uses no authoring dependencies. The actual worker test uses disposable identities and receipts, no provider credentials.

```sh
python -m unittest discover -v
python -m unittest growth.check_listings -v
docker build -t autoforge-sandbox:local .
docker build -f Dockerfile.worker -t autoforge-worker:local .
docker run --rm --network none -e AUTOFORGE_EXPORT_TESTS=1 autoforge-worker:local python -m unittest discover -v
```

To reconstruct the workbook sources in a separate authoring environment, use Python 3.12 with XlsxWriter 3.2.9, openpyxl 3.1.5 and PyMuPDF 1.26.6. Use the reviewed local worker image above. No outputs are written to the repository.

```sh
set -e
tools=production/workbooks/tools
work=$(mktemp -d)
python "$tools/build.py" "$work/raw"
bash "$tools/convert.sh" "$work/raw" "$work/calc"
python "$tools/check.py" "$work/calc"
```

The raw files have no cached results. Calc recalculates, saves and exports single-page proofs. The checker compares formula cells, inputs and saved values to the committed templates. It exercises changes to opening cash, purchases, incomplete stock, duplicate rows, payments and expiry dates. Regeneration can change Office and PDF metadata. Only the committed originals reproduce the pinned ZIPs. test_production_portfolio verifies these outputs and compares every bundle member to the singles. No standalone release builder is needed.
