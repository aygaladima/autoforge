# Sandbox architecture

One Python application owns SQLite transactions and a durable job queue. Growth submits offers and campaigns. Core resolves prices from the catalog, creates pending orders and accepts only verified provider events matching order, amount and currency. Production consumes queued jobs and returns a deliverable. Core checks quality before granting scoped download access. Only core writes payment and audit records.

Each contracts/v1/*.json file defines one JSON object. mocks.json provides a linked sample set keyed by entity name. IDs are opaque, amounts are integer minor units, currencies are uppercase ISO codes. Resolve offer_id using kind. Validate foreign keys and state transitions in the consuming application. Use synthetic customer references only. Add incompatible formats under a new version. To recover a broken contract consumer pin the prior reviewed revision and rerun tests before upgrading.
