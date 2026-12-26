# Production handoff for sandbox v1

See the [integrated workbook catalogue](PORTFOLIO.md) for the five additional owner-gated products and the Agent 3 API. This page covers the four original offers.

All four offers are original prototypes awaiting template, licence, price and launch approval. No sales or outbound actions. Agent 3 can read catalog.json for the four exact v1 records in USD cents. Keep p1 and s1 as fixtures only. The demo shop delivers one Flat OpenDocument. The integrated order API can instead select one converted file or a ZIP. See the [inventory](INVENTORY.md). Sample previews use order DEMO. Never serve a preview in place of a personalized download.

|ID and category|Proposed price|Version 1.0 scope and preview|
|---|---:|---|
|pricing-v1 · Business planning|USD 7|[Price and profit planner](planner.fods) compares six products using editable units, cost and selling price. Includes sample data and instructions.|
|planner-v1 · Spreadsheet customization|USD 12|[Personalized planner](previews/planner-v1.fods) labels the same six rows with business, currency and item names. Numeric values remain illustrative. No currency conversion.|
|brief-v1 · Document preparation|USD 9|[Project brief](previews/brief-v1.fodt) formats a supplied objective, scope, acceptance criteria and deadline. No legal drafting.|
|billing-v1 · Billing documents|USD 6|[Quotation](previews/Quotation.fodt) or [invoice](previews/Invoice.fodt) for one item. Quantity times unit price gives the total. No tax, discount, fees, payment instructions or compliance certification.|

Read [the customer guide](GUIDE.md) for compatibility, proposed rights and usage. Keep it available beside downloads. Examples are synthetic. Prices above are independent of amounts displayed in generated documents.

## Agent 1 integration

Use Python 3.12 with the root requirements. Flat rendering needs no converter. Commercial workers need the exact LibreOffice version in exports.py, Poppler, Liberation fonts, Linux seccomp and private temporary storage. Run from the repository root.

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

For durable work use `integration.application(path)` in the API, shop and worker. The in-memory example above exercises the adapter alone. Keep the database private. Use the same revision in every process.

### Requirements and recovery

* requirements.SCHEMAS defines closed JSON objects. examples.json shows each service. Only note is optional on documents. Use one-line ASCII labels starting with a letter or digit, supported punctuation, no doubled or trailing spaces. Six distinct item names up to 14 characters each. Dates use ISO calendar days. Billing until means due date or quote expiry on or after issue. unit_minor is integer cents or kobo. Supported labels are USD, GBP, EUR and NGN.
* Accept only bounded decoded data from trusted intake. Reject uploads, duplicate JSON keys and extra fields before queueing. Limit request bytes to 4096 at intake. No extraction, executable content, macros, prompts, customer paths or temporary output files. The adapter escapes text and inserts only literal cell strings. Never edit cached XML numbers manually. Edit through Calc.
* Bind requirements to the authenticated order, customer and offer. The demo snapshots a trusted mapping. Core persists a private snapshot with each integrated service order and verifies its binding on each attempt. Preserve it across restarts and pin the offer version and template. Never reuse IDs. Restrict DB and backups to the worker and operator. Purge snapshots, grants and artifacts under an owner-approved retention schedule. Until then use disposable synthetic data only.
* Core owns payment, job uniqueness, audit and grants. Supply queued or running jobs and matching paid orders with ASCII alphanumeric, underscore or hyphen order IDs. Job ID becomes file ID. Retries are deterministic for the same binding. No external side effects. Mismatches, unknown offers, missing fields, damaged templates or output differences raise before approval. Core retries after 5 and 10 seconds and logs review_required on failure three. Inspect the failed order privately, restore the reviewed template or correct the binding under operator control and requeue using Store.requeue. Never requeue delivered orders. Roll back code, catalogue and DB snapshot together as described in the root README.
* Maintain planner.fods as the editable master. Recheck all formulas, print layout and sample numbers before updating MASTER_HASH and previews together. Keep the owner backup separate. See CHECKPOINT.md for tested versions and evidence.

### Integrated delivery

Use `Store.create(customer, kind, offer_id, fields, output=fmt)` with the authenticated customer. The API accepts a single optional `X-Format` header. Omit it for FODS or FODT. Select `xlsx` for a planner, `docx` for a document, or `pdf` or `zip` for either. The demo shop always uses the default. A ZIP contains the exact original, converted editable file, static preview and guide. Only the ZIP includes all four. No converter is required on the buyer's machine to generate the requested format.

Start `DB=/path/to/private-test.db python app.py worker` against the same database. Core verifies the snapshot and runs the commercial exporter offline in a bounded child while renewing the job lease. Check the heartbeat and artifact metadata, approve only a ready order and download with the buyer's single-use grant. On interruption restart with the same DB and wait for the lease to expire. Never resubmit fields, attach a different order or deliver a sample. On converter drift review the security update, rerun the complete matrix with the candidate pin in isolation and review the resulting PDFs before adopting it.

See [checks and release gates](READINESS.md). Use `python -m production.review ../review-samples` only for synthetic review in a new directory.
