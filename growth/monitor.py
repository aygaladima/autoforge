"""Read-only reporting on a private integrated sandbox database."""
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path


def report(db):
    actions = Counter()
    sources = Counter()
    for detail, count in db.execute("""SELECT detail,count(*) FROM activity
                                      WHERE category='growth' GROUP BY detail"""):
        parts = detail.split(" / ")
        if len(parts) == 3:
            action, key, source = parts
            actions[action, key] += count
            sources[source] += count
    groups = {}
    excluded = 0
    attributed = 0
    for key, currency, status, provider, amount, verified, paid_currency, source in db.execute("""
        SELECT o.offer_id,o.currency,o.status,v.provider,o.amount,p.amount,p.currency,a.detail
        FROM orders o LEFT JOIN payments p ON o.id=p.order_id AND p.status='verified'
        LEFT JOIN providers v ON v.oid=o.id
        LEFT JOIN activity a ON a.id=o.id AND a.category='shop-source'"""):
        if provider != "simulation" or amount != verified or currency != paid_currency:
            excluded += 1
            continue
        if source:
            attributed += 1
        group = groups.setdefault((key, currency, source or "unattributed"), Counter())
        group["receipts"] += 1
        group["minor_units"] += verified
        group[status] += 1
    attempts = sum(v for (action, _), v in actions.items() if action == "checkout")
    return dict(mode="simulation only", shop_attempts=attempts, linked_receipts=attributed,
                checkout_to_linked_receipt=attributed / attempts if attempts >= attributed and attempts else None,
                excluded_or_unverified_orders=excluded,
                events=[dict(action=a, offer=k, count=v) for (a, k), v in sorted(actions.items())],
                events_by_source=dict(sources),
                receipts=[dict(offer=k, currency=c, source=s, **counts)
                          for (k, c, s), counts in sorted(groups.items())])


if __name__ == "__main__":
    with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        print(json.dumps(report(db), indent=2))
