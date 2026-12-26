"""Private instance boundaries and non-identifying operational checks."""
import os
import merchant
import shutil
import time


def bind_profile(db, private):
    """Persist the profile even when demo sessions expire or workers restart."""
    target, forbidden = ("private-v1","demo-v1") if private else ("demo-v1","private-v1")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM migrations WHERE name=?", (forbidden,)).fetchone():
            raise ValueError("Use separate demo and private volumes")
        if private:
            if db.execute("""SELECT 1 FROM shop_sessions UNION ALL
                    SELECT 1 FROM orders o LEFT JOIN accounts a ON a.id=o.customer_id
                    WHERE a.id IS NULL OR a.role!='customer' LIMIT 1""").fetchone():
                raise ValueError("Unowned orders or demo sessions in private database")
        elif db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            raise ValueError("Accounts cannot run in demo mode")
        db.execute("INSERT OR IGNORE INTO migrations VALUES(?)",(target,))


def report(store):
    health = store.operational_health()
    db = store.db
    path = db.execute("PRAGMA database_list").fetchone()[2]
    free = shutil.disk_usage(path or ".").free
    now = int(time.time())
    stale = db.execute("SELECT count(*) FROM claims WHERE until<=?",(now,)).fetchone()[0]
    denied = db.execute("""SELECT count(*) FROM activity WHERE category='security'
        AND detail='denied' AND created>=datetime('now','-5 minutes')""").fetchone()[0]
    overdue = db.execute("""SELECT count(*) FROM jobs WHERE status='queued' AND due>0 AND due<?""",
                         (now-300,)).fetchone()[0]
    alerts = dict(payment_review=sum(1 for _ in payment_reviews(db)) + db.execute(
                      "SELECT count(*) FROM payment_cases WHERE outcome IS NULL").fetchone()[0],
                  test_window_closed=bool(os.getenv("PAYSTACK_USD_TEST") and not merchant.current()),
                  worker_missing=not health["worker"], failed=health["failed"], urgent=health["urgent"],
                  stale_claims=stale, overdue_retries=overdue, denial_burst=denied>=12,
                  low_disk=free < 512*1024**2, paused=health["paused"])
    return dict(ok=not any(alerts.values()), alerts=alerts, queued=health["queue"])


def payment_reviews(db):
    """Stalled reservations and inconsistent test receipts need operator review."""
    return db.execute("""
        SELECT c.oid, c.state FROM checkout c
        JOIN orders o ON o.id=c.oid
        LEFT JOIN payments p ON p.order_id=c.oid
        LEFT JOIN providers v ON v.oid=c.oid
        WHERE c.provider IS NOT ? OR o.currency IS NOT 'USD'
           OR c.state IS NULL OR c.state NOT IN ('initializing','pending','verified')
           OR (c.state='initializing' AND NOT EXISTS (
                SELECT 1 FROM audit a WHERE a.order_id=c.oid AND a.action IN ('test_checkout_requested','live_checkout_requested')
                AND a.created>datetime('now','-15 minutes')))
           OR (c.state='verified' AND (v.provider IS NOT c.provider OR p.status IS NOT 'verified'
                OR p.currency IS NOT o.currency OR p.amount IS NOT o.amount))
           OR (c.state!='verified' AND p.id IS NOT NULL)
        ORDER BY c.rowid""",("paystack-live" if merchant.live() else "paystack-test",))
