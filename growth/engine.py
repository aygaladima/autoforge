"""Persistent private acquisition jobs. No publisher or sender runs here."""
from contextlib import closing
from datetime import datetime, timedelta
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from access import secret
from growth.calendar_review import LAGOS, execute
from growth.desk import campaign_pass, check, USD
from growth.outreach import enabled, run
from growth.sources import poll


def upgrade(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='orders'").fetchone():
        raise ValueError("Use a dedicated register")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='controls'").fetchone():
        run(db, "init")
    execute(db, "report")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS sources(name TEXT PRIMARY KEY, kind TEXT, url TEXT UNIQUE,
        interval INTEGER, terms TEXT, expires INTEGER, active INTEGER DEFAULT 0,
        due INTEGER DEFAULT 0, attempts INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS leads(domain TEXT, token TEXT, source TEXT, stamp INTEGER, observed INTEGER,
        deadline INTEGER, offer TEXT, segment TEXT, points INTEGER, reasons TEXT, reference TEXT, state TEXT,
        PRIMARY KEY(domain,token));
    CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, at INTEGER, task TEXT, state TEXT, matches INTEGER);
    CREATE TABLE IF NOT EXISTS reports(period TEXT, start INTEGER, end INTEGER, body TEXT, PRIMARY KEY(period,start));
    CREATE TABLE IF NOT EXISTS pulse(id INTEGER PRIMARY KEY, at INTEGER);
    CREATE TABLE IF NOT EXISTS visits(at INTEGER, kind TEXT, offer TEXT, visitor TEXT, mode TEXT);
    CREATE INDEX IF NOT EXISTS visits_at ON visits(at);
    CREATE TABLE IF NOT EXISTS contacts(id TEXT PRIMARY KEY, address BLOB, state TEXT, requested INTEGER,
        confirmed INTEGER, proof TEXT, token TEXT UNIQUE, offer TEXT);
    CREATE TABLE IF NOT EXISTS enquiries(id TEXT PRIMARY KEY, at INTEGER, offer TEXT, content BLOB, state TEXT);
    CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, channel TEXT, recipient TEXT, offer TEXT,
        body TEXT, state TEXT, created INTEGER, attempted INTEGER, UNIQUE(channel,recipient,body));
    CREATE TRIGGER IF NOT EXISTS pause_queue AFTER INSERT ON controls WHEN NEW.enabled=0 BEGIN
        UPDATE outbox SET state='cancelled' WHERE state IN ('review','approved')
        AND (NEW.name='global' OR NEW.name=offer);
    END;
    CREATE TRIGGER IF NOT EXISTS recovery_lock AFTER UPDATE OF enabled ON controls
    WHEN NEW.name='global' AND NEW.enabled=0 BEGIN
        UPDATE sources SET active=0;
        UPDATE outbox SET state='cancelled' WHERE state IN ('review','approved');
        DELETE FROM pulse;
    END;
    CREATE TRIGGER IF NOT EXISTS optout AFTER UPDATE OF state ON contacts WHEN NEW.state='suppressed' BEGIN
        UPDATE outbox SET state='cancelled' WHERE recipient=NEW.id AND state IN ('review','approved');
    END;
    """)


def commerce(path):
    """Cumulative verified live receipts only. Never project sales from visits."""
    if not path:
        return None
    with closing(sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=ro", uri=True)) as store:
        store.execute("BEGIN")
        attempts = store.execute("""SELECT count(*) FROM checkout c JOIN orders o ON o.id=c.oid
            WHERE c.provider='paystack-live' AND o.currency='USD'""").fetchone()[0]
        customers, orders, gross = set(), 0, 0
        for person, key, cents in store.execute("""SELECT o.customer_id,o.offer_id,o.amount FROM orders o
            JOIN providers v ON v.oid=o.id JOIN payments p ON p.order_id=o.id
            JOIN checkout c ON c.oid=o.id WHERE c.provider='paystack-live' AND v.provider=c.provider
            AND c.state='verified' AND p.status='verified' AND o.currency='USD' AND p.currency='USD'
            AND p.amount=o.amount AND o.status IN ('paid','ready','delivered')
            AND NOT EXISTS (SELECT 1 FROM payment_cases x WHERE (x.oid=o.id OR x.oid IS NULL)
                AND (x.outcome IS NULL OR x.outcome NOT IN ('cleared','unrelated')))"""):
            if USD.get(key) == cents:
                customers.add(person)
                orders += 1
                gross += cents
        return dict(customers=len(customers), orders=orders, verified_usd_cents=gross,
                    live_checkouts=attempts, checkout_conversion_pct=round(100*orders/attempts,2) if attempts else None)


def metrics(db, start, end):
    report = {}
    for mode in ("synthetic", "public"):
        rows = {}
        for key, views, previews, signups, enquiries in db.execute("""WITH visitors AS (
            SELECT offer,visitor,min(CASE WHEN kind='view' THEN at END) first_view,
                max(CASE WHEN kind='preview' THEN at END) preview,
                max(CASE WHEN kind='signup' THEN at END) signup, sum(kind='enquiry') enquiries
            FROM visits WHERE mode=? AND at>=? AND at<? GROUP BY offer,visitor)
            SELECT offer,count(*),sum(coalesce(preview>=first_view,0)),sum(coalesce(signup>=first_view,0)),
                sum(enquiries) FROM visitors WHERE first_view IS NOT NULL GROUP BY offer""",
            (mode, start, end)):
            advice = "Insufficient observations"
            if views >= 20:
                advice = ("Test a clearer worked example above the PDF link" if previews*5 < views
                          else "Review consent wording and product fit" if signups*20 < views
                          else "Keep the current page and compare another period")
            rows[key] = dict(viewing_browsers=views, previews=previews, waiting_list_requests=signups,
                             enquiries=enquiries, signup_pct=round(100*signups/views, 2) if views else None,
                             recommendation=advice)
        report[mode] = rows
    report["screened"] = [list(row) for row in db.execute("""SELECT domain,offer,count(*),sum(points>=70)
        FROM leads WHERE observed>=? AND observed<? AND deadline>=? AND points>0 AND state!='dismissed'
        GROUP BY domain,offer""", (start, end, end))]
    return report


def summarize(db, now):
    day = datetime.fromtimestamp(now, LAGOS).replace(hour=0, minute=0, second=0, microsecond=0)
    for period, boundary, span in (("daily", day, 1), ("weekly", day-timedelta(days=day.weekday()), 7)):
        end = int(boundary.timestamp())
        last = db.execute("SELECT max(end) FROM reports WHERE period=?", (period,)).fetchone()[0]
        start = max(last or end-span*86400, end-7*span*86400)
        while start < end:
            until = start+span*86400
            body = metrics(db, start, until)
            body["live_totals_at_generation"] = commerce(os.getenv("ACQUISITION_STORE"))
            body["generated"] = now
            db.execute("INSERT OR IGNORE INTO reports VALUES(?,?,?,?)", (period,start,until,json.dumps(body)))
            start = until


def tick(db, now, *, offline=False):
    check()
    with db:
        db.execute("UPDATE history SET state='interrupted' WHERE state='running'")
        db.execute("DELETE FROM visits WHERE at<?", (now-60*86400,))
        db.execute("DELETE FROM enquiries WHERE at<?", (now-30*86400,))
        db.execute("UPDATE contacts SET state='expired',address=NULL WHERE state='pending' AND requested<?",
                   (now-7*86400,))
        db.execute("DELETE FROM history WHERE at<? AND state!='running'", (now-90*86400,))
        summarize(db, now)
    if enabled(db, "global"):
        for name, in db.execute("SELECT name FROM sources WHERE active=1 AND due<=? AND expires>? "
                                "AND attempts<3 AND (?=0 OR kind='fixture') ORDER BY due LIMIT 20",
                                (now,now,offline)).fetchall():
            poll(db, name, now)
        # Replay yesterday's remaining slots and today's elapsed slots. Editions deduplicate by ISO week.
        moment = datetime.fromtimestamp(now, LAGOS)
        for slot in (moment.replace(hour=23)-timedelta(days=1), moment):
            campaign_pass(db, slot, editorial=True)
    with db:
        db.execute("INSERT OR REPLACE INTO pulse VALUES(1,?)", (now,))


def health(db, now):
    row = db.execute("SELECT at FROM pulse WHERE id=1").fetchone()
    alerts = dict(stale=not row or not 0 <= now-row[0] <= 900,
                  blocked_sources=db.execute("""SELECT count(*) FROM sources
                      WHERE active=1 AND (attempts>=3 OR expires<=?)""", (now,)).fetchone()[0],
                  uncertain=db.execute("SELECT count(*) FROM outbox WHERE state='uncertain'").fetchone()[0])
    alerts["unresolved_enquiries"] = db.execute(
        "SELECT count(*) FROM enquiries WHERE state='new' AND at<?", (now-86400,)).fetchone()[0]
    if os.getenv("ACQUISITION_BACKUP"):
        from checks.monitor import backup_overdue
        alerts["backup_overdue"] = backup_overdue(os.environ["ACQUISITION_BACKUP"], 86400)
    return dict(ok=not any(alerts.values()), alerts=alerts, paused=not enabled(db, "global"))


def serve(path, once=False, interval=60, *, offline=False):
    # One writer for scheduler work. The separate web and operator processes still use short transactions.
    with open(str(path)+".lock", "a") as lock, closing(sqlite3.connect(path, timeout=10)) as db:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        upgrade(db)
        while True:
            tick(db, int(time.time()), offline=offline)
            if once:
                return
            time.sleep(interval)


def archive(source, destination, restore=False):
    from vault import crypt
    key = bytes.fromhex(secret("BACKUP_KEY"))
    target = Path(destination)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        snapshot, envelope = Path(folder)/"snapshot", Path(folder)/"archive"
        if restore:
            crypt(source, snapshot, key, True)
            with closing(sqlite3.connect(snapshot)) as db:
                if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError
                run(db, "stop")
                with db:
                    db.execute("UPDATE outbox SET state='cancelled' WHERE state IN ('review','approved')")
                    db.execute("UPDATE sources SET active=0")
                    db.execute("DELETE FROM pulse")
            os.link(snapshot, target)
        else:
            with closing(sqlite3.connect(Path(source).resolve(strict=True).as_uri()+"?mode=ro", uri=True)) as db:
                db.execute("SELECT count(*) FROM sources")
                with closing(sqlite3.connect(snapshot)) as copy:
                    db.backup(copy)
            crypt(snapshot, envelope, key, False)
            os.link(envelope, target)
