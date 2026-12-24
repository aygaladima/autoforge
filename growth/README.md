# Growth sandbox

Run from the repository root with the foundation dependencies. Run `python -m unittest discover -v` before integration. Single trusted operator, single process, synthetic fixtures only.

## Agent 1 interface

Use `growth.adapter.Growth()` or `sample()` for the v1 mock catalogue. Call add(kind, offer) once per typed ID. Resolve using offer(kind, offer_id). Inputs are flat v1 objects with printable, trimmed strings and positive SQLite integer prices. Use draft(record) for a new marketing_campaign. Only trusted local code may call transition(id, "approved") or revoke with transition(id, "draft"). Never expose these methods over HTTP. Approval only enables local simulation. Invalid input raises ValueError. Fix the record before retrying. Use a new campaign ID for a different offer.

Use record(event_id, action, kind, offer_id, source, campaign) with opaque synthetic event IDs. Identical retries return False. Conflicts fail. Reserve campaign IDs for previews. Read events and history for diagnostics. Use checkout(store, kind, offer_id) only on a fresh private core Store. Core simulate owns the order, receipt and amount. No shared DB migrations. Use report(store) with that same store. It joins only linked orders to Core dashboard receipts, counts events rather than unique visitors, and divides paid orders by attempts. No attempts yields null. All amounts are simulated by currency. No actual revenue, costs, disputes or refunds are inferred.
