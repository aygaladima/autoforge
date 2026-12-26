"""Local USD owner operations. No provider, mail, publication or scheduler."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import time

from growth.calendar_review import execute
from growth.outreach import PURPOSE, prepare_draft
from growth.support import ESCALATE
from production.portfolio import INDEX

USD = {"pricing-v1": 700, "planner-v1": 1200, "brief-v1": 900, "billing-v1": 600,
       "cash13-v1": 1200, "reorder-v1": 900, "followup-v1": 800,
       "collections-v1": 1600, "operations-v1": 2200}
OFF_FLAGS = ("PAYSTACK_USD_TEST", "PAYSTACK_NGN_TEST", "PAYSTACK_FILE", "PAYSTACK_APPROVAL_FILE",
             "NGN_PRICES_FILE", "STRIPE_TEST_SECRET")


def check():
    catalogue = {key: (row["currency"], row["amount"]) for (_, key), row in INDEX.items()}
    if catalogue != {key: ("USD", amount) for key, amount in USD.items()}:
        raise ValueError("Unreviewed catalogue")
    if any(os.environ.get(name) for name in OFF_FLAGS):
        raise ValueError("Unexpected provider or price configuration")
    return dict(currency="USD", prices_cents=USD, processor="Paystack", merchant="under review",
                scope="local rehearsal process", provider_enabled=False, spending_limit_cents=0)


def campaign_pass(db, now=None, *, editorial=False):
    """Prepare due editorial and opt-in drafts. No transport. Recheck each decision."""
    check()
    counts = Counter()

    def prepare(db, key):
        if editorial:
            from growth.channels import enqueue
            enqueue(db, key, int(now.timestamp()))
        people = db.execute("""SELECT person FROM consent WHERE state='confirmed' AND purpose=?
            AND NOT EXISTS (SELECT 1 FROM drafts WHERE drafts.person=consent.person AND campaign=?)
            ORDER BY person""", (PURPOSE, key)).fetchall()
        for person, in people:
            decision = prepare_draft(db, person, key)
            db.execute("INSERT INTO log(action,subject,result) VALUES('draft',?,?)",
                       (person + " " + key, decision))
            counts[decision] += 1

    calendar = execute(db, "due", now=now, on_edition=prepare)
    return dict(mode="synthetic only", sent=False, published=False, decisions=dict(counts),
                editions=calendar["reviews"], register=execute(db, "report"))


def digest(db, now=None):
    """One snapshot of the private test store, without names, order IDs or raw fields."""
    check()
    now = int(time.time()) if now is None else now
    issues = Counter()
    totals = {key: Counter() for key in USD}
    for key, status, currency, amount, provider, state, source, paid, unit, verified, artifact in db.execute("""
        SELECT o.offer_id,o.status,o.currency,o.amount,c.provider,c.state,v.provider,
               p.amount,p.currency,p.status,a.oid IS NOT NULL
        FROM orders o LEFT JOIN checkout c ON c.oid=o.id
        LEFT JOIN providers v ON v.oid=o.id
        LEFT JOIN payments p ON p.order_id=o.id LEFT JOIN artifacts a ON a.oid=o.id"""):
        if key not in USD or currency != "USD" or amount != USD[key]:
            issues["review_catalogue_or_currency"] += 1
            continue
        if source == "simulation":
            issues["isolate_simulation"] += 1
            continue
        if status == "pending" and source is None and verified is None and state != "verified":
            totals[key]["pending"] += 1
            if state:
                issues["reconcile_before_retry"] += 1
            continue
        if not (provider == source == "paystack-test" and state == verified == "verified"
                and paid == amount and unit == currency):
            issues["reconcile_receipt"] += 1
            continue
        totals[key]["verified_test_receipts"] += 1
        totals[key]["test_cents"] += paid
        if status in ("ready", "delivered") and artifact:
            totals[key][status] += 1
        elif status == "paid":
            totals[key]["awaiting_worker"] += 1
        else:
            issues["review_fulfilment"] += 1
    queue = Counter()
    for topic, priority, created in db.execute(
            "SELECT topic,priority,created FROM tickets WHERE resolved_by IS NULL"):
        if topic not in ESCALATE:
            topic = "Other"
        if priority == "urgent" or topic in ("Security incident", "Sensitive issue", "Refund or dispute"):
            level = "urgent"
        elif created <= now - 86400:
            level = "overdue"
        else:
            level = "normal"
        queue[level, topic] += 1
    urgent = sum(n for (level, _), n in queue.items() if level != "normal")
    return dict(mode="private test only", currency="USD", orders=totals, exceptions=issues,
                attention=bool(issues or urgent),
                unresolved=[dict(priority=k, topic=t, count=n) for (k, t), n in sorted(queue.items())])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "campaigns", "triage"))
    args = parser.parse_args()
    try:
        result = check()
        if args.action != "check":
            marketing = args.action == "campaigns"
            name = "GROWTH_REGISTER" if marketing else "DB"
            path = Path(os.environ[name]).resolve(strict=True)
            uri = path.as_uri() + ("?mode=rw" if marketing else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True)) as db:
                if marketing and db.execute("SELECT 1 FROM sqlite_master WHERE name='pulse'").fetchone():
                    # RC1 and A1 invoke this entry point without network or provider secrets.
                    from growth.engine import health, serve
                    serve(path, once=True, offline=True)
                    status = health(db, int(time.time()))
                    waiting = db.execute("SELECT count(*) FROM sources WHERE active=1 AND kind!='fixture'").fetchone()[0]
                    result = dict(mode="offline", sent=False, published=False, health=status,
                                  network_sources_skipped=waiting, attention=bool(waiting or not status["ok"]))
                elif marketing:
                    result = campaign_pass(db)
                else:
                    db.execute("BEGIN")
                    result = digest(db)
        print(json.dumps(result, indent=2))
        if result.get("attention"):
            raise SystemExit(2)
    except (OSError, KeyError, ValueError, sqlite3.Error):
        raise SystemExit("Stopped. Check USD catalogue, disabled provider flags and database selection.") from None


if __name__ == "__main__":
    main()
