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
    funnel = Counter()
    attempts_by_channel = Counter()
    linked_by_channel = Counter()
    orders = Counter()
    for detail, count in db.execute("""SELECT detail,count(*) FROM activity
                                      WHERE category='growth' GROUP BY detail"""):
        parts = detail.split(" / ")
        if len(parts) == 3:
            action, key, source = parts
            actions[action, key] += count
            sources[source] += count
            funnel[key, source, action] += count
            if action == "checkout":
                attempts_by_channel[key, source] += count
    groups = {}
    excluded = 0
    attributed = 0
    for key, currency, status, provider, amount, verified, paid_currency, source in db.execute("""
        SELECT o.offer_id,o.currency,o.status,v.provider,o.amount,p.amount,p.currency,a.detail
        FROM orders o LEFT JOIN payments p ON o.id=p.order_id AND p.status='verified'
        LEFT JOIN providers v ON v.oid=o.id
        LEFT JOIN activity a ON a.id=o.id AND a.category='shop-source'"""):
        if provider == "simulation":
            orders[key, status] += 1
        if (provider != "simulation" or type(verified) is not int or verified <= 0
                or amount != verified or not currency or currency != paid_currency):
            excluded += 1
            continue
        if source:
            attributed += 1
            linked_by_channel[key, source] += 1
        group = groups.setdefault((key, currency, source or "unattributed"), Counter())
        group["receipts"] += 1
        group["minor_units"] += verified
        group[status] += 1
    attempts = sum(v for (action, _), v in actions.items() if action == "checkout")
    consistent = not (linked_by_channel - attempts_by_channel)
    return dict(mode="simulation only", shop_attempts=attempts, linked_receipts=attributed,
                simulation_orders=[dict(offer=k, status=s, count=n)
                                   for (k, s), n in sorted(orders.items())],
                channels=[dict(offer=k, source=s, attempts=attempts_by_channel[k, s],
                               linked_receipts=linked_by_channel[k, s])
                          for k, s in sorted(attempts_by_channel | linked_by_channel)],
                checkout_to_linked_receipt=attributed / attempts if consistent and attempts else None,
                excluded_or_unverified_orders=excluded,
                events=[dict(action=a, offer=k, count=v) for (a, k), v in sorted(actions.items())],
                events_by_source=dict(sources),
                source_events=[dict(offer=k, source=s, action=a, count=n)
                               for (k, s, a), n in sorted(funnel.items())],
                receipts=[dict(offer=k, currency=c, source=s, **counts)
                          for (k, c, s), counts in sorted(groups.items())])


if __name__ == "__main__":
    with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        print(json.dumps(report(db), indent=2))


def studio_traffic(db):
    """Aggregate private request counts. Refreshes count separately."""
    return dict(db.execute("""SELECT detail,count(*) FROM activity
        WHERE category='studio-request' GROUP BY detail"""))
