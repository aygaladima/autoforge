# Sandbox architecture

One Python application owns SQLite transactions and a durable job queue. Growth submits offers and campaigns. Core resolves prices from the catalog, creates pending orders and accepts only verified provider events matching order, amount and currency. Production consumes queued jobs and returns a deliverable. Core checks quality before granting scoped download access. Only core writes payment and audit records.

Each contracts/v1/*.json file defines one JSON object. mocks.json provides a linked sample set keyed by entity name. IDs are opaque, amounts are integer minor units, currencies are uppercase ISO codes. Resolve offer_id using kind. Validate foreign keys and state transitions in the consuming application. Use synthetic customer references only. Add incompatible formats under a new version. To recover a broken contract consumer pin the prior reviewed revision and rerun tests before upgrading.

## Adapter handoff for Agents 2 and 3

Use Python callables injected with Store(path, growth=..., production=...). See test_integration.py for a working pair. The application defaults to adapters.py sandbox fixtures. Keep contracts/v1 unchanged. No external side effects or network calls inside the SQLite transaction.

* Agent 3 implements growth(samples). Return a dictionary with product, service and marketing_campaign lists of v1 objects. Treat samples as read-only. Each (kind, id) must be unique. Campaign references must resolve. Keep product p1 available for the legacy demo. Use ASCII header-safe IDs in this demo. No campaigns are sent.
* Agent 2 implements production(job, order). Both arguments are v1 dictionaries. Return a pair of v1 deliverable metadata and UTF-8 bytes of at most 65536 bytes containing the order ID as a whitespace-delimited word. Require passed quality and matching production_job_id. A repeated job ID must yield a consistent result with no additional side effects. Failures enter bounded retry. This sandbox check covers format and identity only. Domain quality assurance remains with Agent 2.
* Agent 1 wires reviewed adapters into the API and worker together. Keep both processes on the same revision. External workers will need leases and separate artifact storage before remote production can be enabled.
