"""Local payment exceptions. No refund requests, evidence submissions or money movement."""
import hashlib
import json
import re

import access


def notice(store, event, domain="test"):
    """Only called for authenticated provider events. Never store the raw customer payload."""
    topic = event["event"]
    if not re.fullmatch(r"(refund|charge\.dispute)\.[a-z_]{1,40}", topic):
        return False
    data = event.get("data")
    data = data if isinstance(data, dict) else {}
    if data.get("domain", domain) != domain:
        raise ValueError("Unexpected payment domain")
    tx = data.get("transaction")
    details = tx if isinstance(tx, dict) else {}
    ident = details.get("id", tx)
    reference = details.get("reference") or data.get("transaction_reference")
    if details.get("domain",domain) != domain:
        raise ValueError("Unexpected transaction domain")
    # A refund's own reference is not necessarily an order reference.
    receipt = "paystack-"+domain+"-"+str(ident) if type(ident) is int and ident > 0 else None
    if not isinstance(reference,str) or not re.fullmatch("[a-f0-9]{32}",reference):
        reference = None
    fingerprint = hashlib.sha256(json.dumps(event,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if domain == "live":
        fingerprint = "live-"+fingerprint
    db = store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT c.oid,p.id FROM checkout c JOIN orders o ON o.id=c.oid
            LEFT JOIN payments p ON p.order_id=c.oid
            WHERE c.provider=? AND o.currency='USD'
            AND (c.oid=? OR p.id=?) AND (? IS NULL OR c.oid=?)
            AND (? IS NULL OR p.id IS NULL OR p.id=?)""",
            ('paystack-'+domain,reference,receipt,reference,reference,receipt,receipt)).fetchone()
        oid = row["oid"] if row else None
        if not db.execute("INSERT OR IGNORE INTO payment_cases(id,oid,topic) VALUES(?,?,?)",
                          (fingerprint,oid,topic)).rowcount:
            return False
        db.execute("""UPDATE files SET token_hash=NULL,expires=NULL WHERE ? IS NULL OR
                   production_job_id IN (SELECT id FROM jobs WHERE order_id=?)""",(oid,oid))
        if oid is None:
            db.execute("INSERT OR REPLACE INTO controls VALUES('paused','1')")
            access.audit(db,"provider","unmatched payment notice "+fingerprint)
        else:
            store.log(oid,"payment_review")
        return True


def decide(store, actor, case, outcome, order):
    """Record an independently checked outcome. Never resume automatically."""
    if actor["role"] != "owner":
        raise PermissionError()
    if outcome not in ("cleared","refunded","lost","unrelated"):
        raise ValueError("Unknown outcome")
    db = store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT oid,topic FROM payment_cases WHERE id=? AND outcome IS NULL",
                         (case,)).fetchone()
        if not row or (row["oid"] and row["oid"] != order):
            raise ValueError("Invalid case or order")
        if outcome == "unrelated":
            if order or row["oid"]:
                raise ValueError("Bound payment")
        elif not db.execute("""SELECT 1 FROM checkout WHERE oid=? AND provider=?""",
                            (order,"paystack-live" if case.startswith("live-") else "paystack-test")).fetchone():
            raise ValueError("Unknown checkout")
        if row["topic"] == "refund.processed" and outcome == "cleared":
            raise ValueError("Processed refunds stay withheld")
        db.execute("""UPDATE payment_cases SET oid=?,outcome=?,reviewer=?,reviewed=CURRENT_TIMESTAMP
                      WHERE id=?""",(order or None,outcome,actor["id"],case))
        if order:
            store.log(order,"payment_review")
        access.audit(db,actor["id"],"payment case "+case+" "+outcome)
