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
        store.db.execute("INSERT INTO tickets VALUES(?,?,?,?,?,NULL)",
                         (ref,oid,topic,"urgent" if urgent else "normal",int(time.time())))
        store.log(oid,"support_opened")
    return ref


def resolve(store, actor, ref):
    with store.db:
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
