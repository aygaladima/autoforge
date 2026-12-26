"""Local operational tasks. No outbound dispatch or automatic publication."""
import secrets
import time

from growth.support import ESCALATE


def ticket(store, actor, oid, topic):
    if topic not in ESCALATE or not store.db.execute(
        "SELECT 1 FROM orders WHERE id=? AND customer_id=?", (oid, actor["id"])
    ).fetchone():
        raise PermissionError()
    ref = secrets.token_hex(16)
    urgent = topic in ("Security incident", "Sensitive issue", "Refund or dispute")
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        if urgent:
            store.db.execute("""UPDATE files SET token_hash=NULL,expires=NULL WHERE production_job_id IN
                (SELECT j.id FROM jobs j JOIN orders o ON o.id=j.order_id WHERE o.customer_id=?
                AND (o.id=? OR ?='Security incident'))""", (actor["id"],oid,topic))
        store.db.execute("INSERT INTO tickets VALUES(?,?,?,?,?,NULL)",
                         (ref,oid,topic,"urgent" if urgent else "normal",int(time.time())))
        store.log(oid,"support_opened")
    return ref


def resolve(store, actor, ref):
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        order = store.db.execute("""UPDATE tickets SET resolved_by=? WHERE id=? AND resolved_by IS NULL
                                    RETURNING oid""", (actor["id"],ref)).fetchone()
        if not order:
            raise ValueError("Ticket unavailable")
        store.log(order["oid"],"support_resolved")


def housekeeping(db, now):
    # Caller holds the worker heartbeat transaction. Run at most once per minute.
    if not db.execute("""INSERT INTO controls VALUES('maintenance',?)
            ON CONFLICT(name) DO UPDATE SET value=excluded.value
            WHERE cast(controls.value AS INTEGER)<=?""",(str(now), now-60)).rowcount:
        return
    db.execute("DELETE FROM sessions WHERE expires<=?",(now,))
    db.execute("DELETE FROM shop_sessions WHERE expires<=?",(now,))
    db.execute("UPDATE files SET token_hash=NULL WHERE token_hash IS NOT NULL AND expires<=?",(now,))
    db.execute("DELETE FROM throttles WHERE starts<=?",(now-60,))
    for ticket_id, oid in db.execute("""SELECT id,oid FROM tickets WHERE resolved_by IS NULL
            AND priority='normal' AND created<=?""",(now-86400,)).fetchall():
        db.execute("UPDATE tickets SET priority='urgent' WHERE id=?", (ticket_id,))
        db.execute("INSERT INTO audit(id,order_id,action) VALUES(?,?,'support_escalated')",
                   (secrets.token_hex(16),oid))


def releasable(store, oid, customer):
    """Read-only eligibility hint. Repeat under the download write lock."""
    from production.portfolio import INDEX
    from pricing import matches
    import merchant
    row = store.db.execute("""
        SELECT o.* FROM orders o
        JOIN controls c ON c.name='auto.'||o.offer_id AND c.value='1'
        JOIN accounts a ON a.id=o.customer_id AND a.enabled AND a.role='customer'
        JOIN checkout b ON b.oid=o.id AND b.provider=? AND b.state='verified'
        JOIN providers v ON v.oid=o.id AND v.provider=b.provider
        JOIN payments p ON p.order_id=o.id AND p.status='verified'
            AND p.currency=o.currency AND p.amount=o.amount
        JOIN jobs j ON j.order_id=o.id AND j.status='complete' AND j.attempts=1
        JOIN artifacts f ON f.oid=o.id AND f.job=j.id AND f.customer=o.customer_id
        JOIN files d ON d.production_job_id=j.id AND d.quality='passed'
        WHERE o.id=? AND o.customer_id=? AND o.status='ready'
        AND NOT EXISTS (SELECT 1 FROM payment_cases WHERE oid=o.id OR
                            (oid IS NULL AND outcome IS NULL))
        AND NOT EXISTS (SELECT 1 FROM tickets t JOIN orders other ON other.id=t.oid
            WHERE t.resolved_by IS NULL AND (t.oid=o.id OR
                (other.customer_id=o.customer_id AND t.topic='Security incident')))
        AND NOT EXISTS (SELECT 1 FROM audit WHERE order_id=o.id AND
            action IN ('operator_reopened','review_required','grant_issued','support_opened'))
        """, ("paystack-live" if merchant.live() else "paystack-test",oid,customer)).fetchone()
    if not row or store.paused() or not store.offered(row["offer_id"]):
        return False
    offer = INDEX.get((row["kind"], row["offer_id"]))
    return bool(offer and matches(offer, row))


def catalogue(store, payment_modes):
    from production.portfolio import INDEX, PRODUCTS
    from production.requirements import SCHEMAS
    from growth.listings import COPY
    from pricing import prices
    ngn = prices()
    offers = []
    for (kind, key), offer in INDEX.items():
        if not store.offered(key):
            continue
        if key in PRODUCTS:
            item = PRODUCTS[key]
            offers.append(dict(kind=kind, id=key, title=offer["title"], prices={"USD": offer["amount"]},
                               schema=None, formats=["zip"], version=item["version"],
                               summary=item["summary"], components=list(item["components"])))
            continue
        ext = COPY[key][0]
        amounts = {"USD": offer["amount"]}
        if key in ngn:
            amounts["NGN"] = ngn[key]
        offers.append(dict(kind=kind, id=key, title=offer["title"], prices=amounts,
                           schema=SCHEMAS.get(key), formats=[ext, "xlsx" if ext=="fods" else "docx", "pdf", "zip"]))
    from growth.positioning import enrich
    from growth.listings import PREVIEWS
    enrich(offers)
    for offer in offers:
        offer["previews"] = PREVIEWS[offer["id"]]
    return dict(offers=offers, topics=ESCALATE, payment_modes=payment_modes, paused=store.paused())


def check_hold(db, oid):
    if db.execute("""SELECT 1 FROM payment_cases WHERE (oid=? OR oid IS NULL)
                     AND (outcome IS NULL OR outcome IN ('refunded','lost'))""", (oid,)).fetchone():
        raise PermissionError("Payment under review")
    if db.execute("""SELECT 1 FROM orders target JOIN orders related
            ON related.customer_id=target.customer_id JOIN tickets t ON t.oid=related.id
            WHERE target.id=? AND t.resolved_by IS NULL AND
            (t.topic='Security incident' OR (t.oid=target.id AND t.topic IN
            ('Refund or dispute','Sensitive issue')))""", (oid,)).fetchone():
        raise PermissionError("Operator review required")
