# Production handoff for sandbox v1

All four offers are original prototypes awaiting template, licence, price and launch approval. No sales or outbound actions. Agent 3 can read catalog.json for the four exact v1 records in USD cents. Keep p1 and s1 as fixtures only. Default delivery is one editable Flat OpenDocument. A separate private review database can instead deliver a ZIP. Sample previews use order DEMO. Never serve a preview in place of a personalized download.

|ID and category|Proposed price|Version 1.0 scope and preview|
|---|---:|---|
|pricing-v1 · Business planning|USD 7|[Price and profit planner](planner.fods) compares six products using editable units, cost and selling price. Includes sample data and instructions.|
|planner-v1 · Spreadsheet customization|USD 12|[Personalized planner](previews/planner-v1.fods) labels the same six rows with business, currency and item names. Numeric values remain illustrative. No currency conversion.|
|brief-v1 · Document preparation|USD 9|[Project brief](previews/brief-v1.fodt) formats a supplied objective, scope, acceptance criteria and deadline. No legal drafting.|
|billing-v1 · Billing documents|USD 6|[Quotation](previews/Quotation.fodt) or [invoice](previews/Invoice.fodt) for one item. Quantity times unit price gives the total. No tax, discount, fees, payment instructions or compliance certification.|

Read [the customer guide](GUIDE.md) for compatibility, proposed rights and usage. Keep it available beside downloads. Examples are synthetic. Prices above are independent of amounts displayed in generated documents.

## Integrated operation

See [the inventory](INVENTORY.md) for verified formats, version pins and open approvals. Keep the same reviewed revision on all processes. Use only a private machine and synthetic data. The default integrated shop and worker use integration.application and the immutable service snapshot from Core. Use the root OPERATIONS.md procedure for ordinary flat delivery.

### Automatic ZIP sandbox

Use a new database. The command refuses to change any existing file. Run from the repository root with Python 3.12, the pinned root dependencies, and the versions in INVENTORY.md available on PATH. Bundle export is Linux-only. Keep the stock image on flat delivery. It lacks the Office tools.

```sh
umask 077
export DB="$PWD/bundle-review.db"
python -m production.delivery "$DB"
python app.py shop
```

In a second terminal in the same checkout and environment run `DB="$PWD/bundle-review.db" python app.py worker`. Use the loopback shop at http://127.0.0.1:8090. Review a template, confirm, wait for ready and download once. The default Guide and Review fixtures remain plain text. For all four versioned offers the catalogue, confirmation and attachment use the format recorded by the database mode. Never switch modes by modifying a database. Use different paths for different tests.

The review initializer records production-bundle-review-v1 in the existing migration registry. The marker selects ZIP at order creation. The sole Core converter runs after Core verifies order, customer, reserved job, payload and template revision. The exporter receives only this order through a private pipe. It runs as a separate process group with a fresh profile, a 300-second wall limit with renewal of the 120-second claim every four seconds, CPU and file limits, and a restricted environment. The parent compares the original bytes before returning the v1 envelope. Core validates all members and stores the winning artifact with its digest. PDF metadata can vary between attempts. Serve the stored result. An overdue or failed conversion must go through bounded retry and review. Never provide a sample or change the format to bypass a failure.

A subprocess does not supply OS-level network or filesystem isolation. Before launch Agent 1 must provide an offline sandbox, memory limits, pinned image and fonts, converter process cleanup after abrupt termination, worker health handling for conversions longer than 15 seconds, and claim renewal for any longer budget. Current mode is for controlled review only. For rollback stop all processes, preserve the private database and use a matching backup and code revision. Keep the old storefront on its original flat database.

### Verification

```sh
python -m unittest discover -v
python -m unittest growth.check_listings -v
AUTOFORGE_REAL_LEASE=1 AUTOFORGE_BUNDLE_TESTS=1 AUTOFORGE_EXPORT_TESTS=1 python -m unittest discover -v
python -m production.browser_delivery
python -m production.review ../new-review-samples
```

The full run waits for actual lease expiry and requires the pinned converter. The browser check needs Chromium, Playwright and free port 8090. It starts its own shop and worker on temporary data. The last command makes five synthetic packages only. No customer order should be fulfilled from those files.

### Requirements and recovery

* requirements.SCHEMAS defines closed JSON objects. examples.json shows each service. Only note is optional on documents. Use one-line ASCII labels starting with a letter or digit, supported punctuation, no doubled or trailing spaces. Six distinct item names up to 14 characters each. Dates use ISO calendar days. Billing until means due date or quote expiry on or after issue. unit_minor is integer cents or kobo. Supported labels are USD, GBP, EUR and NGN.
* Accept only bounded decoded data from trusted intake. Reject uploads, duplicate JSON keys and extra fields before queueing. Limit request bytes to 4096 at intake. No archive extraction, macros, executable customer content or customer-selected paths. The adapter escapes text and inserts only literal cell strings. Never edit cached XML numbers manually. Edit through Calc.
* Bind requirements to the authenticated order, customer and offer. Core persists a sealed snapshot with the order and checks it again at payment and worker preparation. Preserve it across restarts and pin the offer version and template. Never reuse IDs. Restrict DB and backups to the worker and operator. Purge snapshots, grants and artifacts under an owner-approved retention schedule. Until then use disposable synthetic data only.
* Core owns payment, job uniqueness, audit and grants. Supply queued or running jobs and matching paid orders with ASCII alphanumeric, underscore or hyphen order IDs. Job ID becomes file ID. Flat originals are deterministic for the same binding. Mismatches, unknown offers, missing fields, damaged templates or output differences raise before approval. Core retries after 5 and 10 seconds and logs review_required on failure three. Inspect the failed order privately, restore the reviewed template or correct the binding under operator control and requeue using Store.requeue. Never requeue delivered orders. Roll back code, catalogue and DB snapshot together as described in the root README.
* Maintain planner.fods as the editable master. Recheck all formulas, print layout and sample numbers before updating MASTER_HASH and previews together. Keep the owner backup separate. See CHECKPOINT.md for tested versions and evidence.
