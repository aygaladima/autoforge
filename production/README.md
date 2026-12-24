# Production handoff for sandbox v1

All four offers are original prototypes awaiting template, licence, price and launch approval. No sales or outbound actions. Agent 3 can read catalog.json for the four exact v1 records in USD cents. Keep p1 and s1 as fixtures only. Each paid order yields one editable, self-contained UTF-8 Flat OpenDocument. Sample previews use order DEMO. Never serve a preview in place of a personalized download.

|ID and category|Proposed price|Version 1.0 scope and preview|
|---|---:|---|
|pricing-v1 · Business planning|USD 7|[Price and profit planner](planner.fods) compares six products using editable units, cost and selling price. Includes sample data and instructions.|
|planner-v1 · Spreadsheet customization|USD 12|[Personalized planner](previews/planner-v1.fods) labels the same six rows with business, currency and item names. Numeric values remain illustrative. No currency conversion.|
|brief-v1 · Document preparation|USD 9|[Project brief](previews/brief-v1.fodt) formats a supplied objective, scope, acceptance criteria and deadline. No legal drafting.|
|billing-v1 · Billing documents|USD 6|[Quotation](previews/Quotation.fodt) or [invoice](previews/Invoice.fodt) for one item. Quantity times unit price gives the total. No tax, discount, fees, payment instructions or compliance certification.|

Read [the customer guide](GUIDE.md) for compatibility, proposed rights and usage. Keep it available beside downloads. Examples are synthetic. Prices above are independent of amounts displayed in generated documents.

## Agent 1 integration

Use Python 3.12 with the root requirements. No production dependency on LibreOffice, an AI subscription, network, new packages or filesystem writes. Run from the repository root.

```sh
python -m unittest discover -v
python -m production.demo
```

The second command uses four independent in-memory stores, simulated signed receipts, the real worker transaction and one-time downloads. See demo.py for the order sequence.

```python
from core import Store
from production import catalog, make_production, production
from production.requirements import validate

# Product-only smoke test. Unbound custom services fail closed.
store = Store(":memory:", growth=catalog, production=production)
# For a trusted single-process service demo after creating the order
# validate(offer_id, fields)
# store.production = make_production({(order_id, customer_id, offer_id): fields})
# store.work()
```

Use exactly one catalogue callback. If composing growth, append only the new rows in catalog.json once. Reject collisions. Agent 1 must include production/ in .dockerignore exceptions and Docker COPY plus test_production.py before image testing, and inject the reviewed pair in both API and worker. Current app.py and image still default to fixtures. For download, encode the JSON content field as UTF-8 without newline conversion. Choose a fixed filename from the offer type, planner.fods or document.fodt. Never use customer fields in paths. Treat bytes as an attachment.

### Requirements and recovery

* requirements.SCHEMAS defines closed JSON objects. examples.json shows each service. Only note is optional on documents. Use one-line ASCII labels starting with a letter or digit, supported punctuation, no doubled or trailing spaces. Six distinct item names up to 14 characters each. Dates use ISO calendar days. Billing until means due date or quote expiry on or after issue. unit_minor is integer cents or kobo. Supported labels are USD, GBP, EUR and NGN.
* Accept only bounded decoded data from trusted intake. Reject uploads, duplicate JSON keys and extra fields before queueing. Limit request bytes to 4096 at intake. No extraction, executable content, macros, prompts, customer paths or temporary output files. The adapter escapes text and inserts only literal cell strings. Never edit cached XML numbers manually. Edit through Calc.
* Bind requirements to the authenticated order, customer and offer. The demo snapshots a trusted mapping. For separate processes Agent 1 needs an immutable private snapshot persisted with the order before work becomes eligible, loaded transactionally for each job. Preserve it across restarts and pin the offer version and template. Never reuse IDs. Restrict DB and backups to the worker and operator. Purge snapshots, grants and artifacts under an owner-approved retention schedule. Until then use disposable synthetic data only.
* Core owns payment, job uniqueness, audit and grants. Supply queued or running jobs and matching paid orders with ASCII alphanumeric, underscore or hyphen order IDs. Job ID becomes file ID. Retries are deterministic for the same binding. No external side effects. Mismatches, unknown offers, missing fields, damaged templates or output differences raise before approval. Core retries after 5 and 10 seconds and logs review_required on failure three. Inspect the failed order privately, restore the reviewed template or correct the binding under operator control and requeue using Store.requeue. Never requeue delivered orders. Roll back code, catalogue and DB snapshot together as described in the root README.
* Maintain planner.fods as the editable master. Recheck all formulas, print layout and sample numbers before updating MASTER_HASH and previews together. Keep the owner backup separate. See CHECKPOINT.md for tested versions and evidence.

### Service intake for Agent 1

For a future JSON endpoint, cap the body at 4096 bytes before reading. Pass the raw UTF-8 bytes and the trusted service ID to `production.requirements.decode_requirements(offer_id, raw)`. This returns a validated field dictionary or raises ValueError. Reject invalid requests before checkout. Never accept the binding key from the body. For the existing synthetic choices Agent 3 can keep calling validate on dictionaries.

Core should store the validated snapshot with the order and supply it on each worker attempt using the existing make_production mapping. This module adds no persistence or queue. The worker restart test uses independent Store connections and supplies the snapshot explicitly after restart. Reproduce with `python -m unittest test_production.Production.test_service_retry_across_worker_restart -v`. Once durable storage is available, replace the test's explicit snapshot restoration with the reviewed core loader in a joint test. A missing binding must never fall back to sample service content.

## Optional commercial formats

See [commercial readiness, previews and reproduction steps](READINESS.md). The existing production callback remains the v1 UTF-8 path. For an isolated offline review use `python -m production.review ../review-samples`. The directory must be new. The commercial ZIP builder accepts only generated content from validated jobs. Do not call it in the core worker transaction or route ZIP bytes through the text download endpoint. Agent 1 owns durable requirements, storage and binary delivery.
