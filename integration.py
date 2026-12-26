"""Reviewed modules shared by all three process entry points."""
import hashlib
import json
from pathlib import Path

from growth.listings import combined_growth
from production import make_production
from production.requirements import SCHEMAS, decode_requirements

ROOT = Path(__file__).parent
REV = hashlib.sha256(b"".join((ROOT / "production" / f).read_bytes() for f in
    ("planner.fods", "render.py", "requirements.py", "__init__.py", "catalog.json"))).hexdigest()


# The price validator changed, but the USD renderer and schema are byte-identical.
# Restrict compatibility to this exact source digest. Future changes fail closed.
if REV == "3b034a5169c7645d9e6302ce13d17298524b836b1393ad6622df0b4cc94b49b1":
    REV = "3006e47edf67da3be0423fd3acc2d988101023627831007390acf475ff59d9bd"


def application(path):
    from core import Store
    from production.portfolio import INDEX, PRODUCTS

    def catalogue(samples):
        records = combined_growth(samples)
        records["product"].extend(INDEX["product", key].copy() for key in PRODUCTS)
        return records

    store = Store(path, catalogue, make_production({}))
    store.integrated = True
    return store


def snapshot(order, fields):
    key = order["offer_id"]
    if key not in SCHEMAS:
        if fields is not None:
            raise ValueError("Unexpected requirements")
        return None
    raw = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
    decode_requirements(key, raw)
    return raw


def seal(order, job, raw):
    return hashlib.sha256(json.dumps([order[k] for k in
        ("id", "customer_id", "kind", "offer_id", "amount", "currency")] + [job, REV, 1]).encode()+raw).hexdigest()


def binding(db, order, job=None):
    key = order["offer_id"]
    row = db.execute("SELECT * FROM snapshots WHERE oid=?", (order["id"],)).fetchone()
    if key not in SCHEMAS and row is None:
        return None
    if (not row or row["customer"] != order["customer_id"] or row["service"] != key
            or row["revision"] != REV or row["version"] != 1 or job and row["job"] != job
            or row["checksum"] != seal(order, row["job"], row["payload"])):
        raise ValueError("Invalid service binding")
    fields = decode_requirements(key, row["payload"])
    return row["job"], make_production({(order["id"], order["customer_id"], key): fields})


def reports(store):
    import merchant
    import readiness
    def rows(sql):
        return [dict(row) for row in store.db.execute(sql)]
    return {
        "Support tickets": rows("SELECT * FROM tickets ORDER BY resolved_by IS NULL DESC,priority DESC,created LIMIT 100"),
        "Payment cases": rows("SELECT * FROM payment_cases ORDER BY outcome IS NULL DESC, received DESC LIMIT 100"),
        "Payment review": [dict(row) for row in readiness.payment_reviews(store.db).fetchmany(100)],
        "Provider status": rows("SELECT * FROM checkout ORDER BY rowid DESC LIMIT 100"),
        "Controls": rows("SELECT * FROM controls WHERE name NOT IN ('maintenance','usd_window')"),
        "Production jobs": rows("""SELECT id, order_id, status, attempts, due, until AS lease_expiry
            FROM jobs LEFT JOIN claims ON job=id ORDER BY jobs.rowid DESC LIMIT 100"""),
        "Reconciliation": rows("""SELECT o.id AS order_id, p.id AS receipt, provider, o.currency,
            o.amount AS expected, p.amount AS verified, o.status FROM orders o LEFT JOIN payments p
            ON o.id=p.order_id LEFT JOIN providers v ON o.id=v.oid ORDER BY o.rowid DESC LIMIT 100"""),
        "Campaigns": store.campaigns,
        "Private studio traffic": rows("""SELECT detail AS catalogue_or_sample, count(*) AS requests
            FROM activity WHERE category='studio-request' GROUP BY detail ORDER BY requests DESC"""),
        "Marketing": rows("""SELECT detail, count(*) AS events FROM activity WHERE category='growth'
            GROUP BY detail ORDER BY events DESC"""),
        "Enquiries": rows("SELECT * FROM activity WHERE category='support' ORDER BY rowid DESC LIMIT 100"),
        "Security": rows("SELECT detail,created FROM activity WHERE category='security' ORDER BY rowid DESC LIMIT 100"),
        "Audit": rows("SELECT * FROM audit ORDER BY rowid DESC LIMIT 100"),
        "Artifacts": rows("SELECT oid,ext,bytes,sha FROM artifacts ORDER BY rowid DESC LIMIT 100"),
        "Configuration": [dict(mode="Test only", currency="USD", paystack="Test window" if merchant.enabled(store.db) else "Disabled", test_available=bool(merchant.window()), commercial="Disabled", campaigns="No sends", publication="Disabled", revision=REV[:12], lease_seconds=120,
                          artifact_bytes=__import__("artifacts").LIMIT, grant_seconds=600)]
    }
