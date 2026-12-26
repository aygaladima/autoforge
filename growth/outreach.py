"""Operator-only rehearsal. Synthetic identities, local drafts and zero transports."""
import argparse
import json
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from growth.discovery import GUIDES
from growth.research import screen

CAMPAIGNS = {data[2]: (path, *data[:2]) for path, data in GUIDES.items()}
PURPOSE = "business-guide email v1"
ACTIONS = ("init", "start", "stop", "approve", "pause", "request", "confirm",
           "withdraw", "suppress", "draft", "review", "audit", "screen")


def initialize(db):
    db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE controls(name TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
        INSERT INTO controls VALUES('global',0);
        CREATE TABLE consent(person TEXT PRIMARY KEY, state TEXT, purpose TEXT);
        CREATE TABLE drafts(person TEXT, campaign TEXT, subject TEXT, body TEXT,
                            status TEXT, PRIMARY KEY(person,campaign));
        CREATE TABLE notices(id TEXT PRIMARY KEY, candidate TEXT);
        CREATE TABLE log(at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT, subject TEXT, result TEXT);
        COMMIT;
    """)


def enabled(db, name):
    return db.execute("SELECT enabled FROM controls WHERE name=?", (name,)).fetchone() == (1,)


def referral_enabled(key):
    """A disabled or unavailable register must never block ordinary shopping."""
    path = os.environ.get("GROWTH_REGISTER")
    if not path or key not in CAMPAIGNS:
        return False
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True,
                                     timeout=.2)) as db:
            return db.execute("""SELECT count(*) FROM controls
                WHERE name IN ('global',?) AND enabled=1""", (key,)).fetchone()[0] == 2
    except (OSError, sqlite3.Error):
        return False


def prepare_draft(db, person, campaign):
    """Caller holds the register write transaction."""
    if not db.in_transaction or not re.fullmatch("demo-[0-9]{4}", person):
        raise ValueError("Expected a synthetic register entry")
    allowed = db.execute("SELECT 1 FROM consent WHERE person=? AND state='confirmed' AND purpose=?",
                         (person, PURPOSE)).fetchone()
    if not allowed or not enabled(db, "global") or not enabled(db, campaign):
        result = "blocked"
    else:
        path, title, summary = CAMPAIGNS[campaign]
        body = f"{summary}\nRead the guide locally at {path}.\nDemo only. Withdraw in the local register."
        change = db.execute("INSERT OR IGNORE INTO drafts VALUES(?,?,?,?,'review')",
                            (person, campaign, title, body))
        result = "owner review" if change.rowcount else "duplicate"
    return result


def run(db, action, person=None, campaign=None, raw=None):
    """Serialize every decision with its audit entry. No customer addresses accepted."""
    if action not in ACTIONS:
        raise ValueError
    needs_person = action in ("request", "confirm", "withdraw", "suppress", "draft")
    if needs_person != (person is not None) or (person is not None and not re.fullmatch("demo-[0-9]{4}", person)):
        raise ValueError
    if (action in ("approve", "pause", "draft")) != (campaign is not None):
        raise ValueError
    if campaign is not None and campaign not in CAMPAIGNS:
        raise ValueError
    if action == "init":
        initialize(db)
    result = "recorded"
    output = {}
    with db:
        db.execute("BEGIN IMMEDIATE")
        if action in ("start", "stop", "approve", "pause"):
            active = action in ("start", "approve")
            db.execute("INSERT OR REPLACE INTO controls VALUES (?,?)", (campaign or "global", active))
            if not active:
                db.execute("""UPDATE drafts SET status='cancelled'
                    WHERE status='review' AND (? IS NULL OR campaign=?)""", (campaign, campaign))
        elif action in ("request", "confirm", "withdraw", "suppress"):
            row = db.execute("SELECT state FROM consent WHERE person=?", (person,)).fetchone()
            state = row[0] if row else None
            if action in ("withdraw", "suppress"):
                new = "suppressed"
                db.execute("UPDATE drafts SET status='cancelled' WHERE person=?", (person,))
            elif action == "request" and state is None:
                new = "pending"
            elif action == "confirm" and state == "pending":
                new = "confirmed"
            else:
                new = None
                result = "blocked or duplicate"
            if new:
                db.execute("INSERT OR REPLACE INTO consent VALUES(?,?,?)", (person, new, PURPOSE))
                result = new
        elif action == "draft":
            result = prepare_draft(db, person, campaign)
        elif action == "review":
            output["drafts"] = db.execute("""SELECT person,campaign,subject,body FROM drafts
                WHERE status='review' ORDER BY person,campaign""").fetchall()
            output["opportunities"] = [json.loads(row[0]) for row in db.execute("SELECT candidate FROM notices")]
        elif action == "screen":
            added = 0
            for candidate in screen(raw):
                added += db.execute("INSERT OR IGNORE INTO notices VALUES(?,?)",
                                    (candidate["id"], json.dumps(candidate))).rowcount
            output["added_for_review"] = added
        elif action == "audit":
            output["activity"] = db.execute("SELECT * FROM log ORDER BY rowid DESC LIMIT 100").fetchall()
            output["suppressed"] = [r[0] for r in db.execute("SELECT person FROM consent WHERE state='suppressed'")]
        subject = " ".join(x for x in (person, campaign) if x)
        db.execute("INSERT INTO log(action,subject,result) VALUES(?,?,?)", (action, subject, result))
    return dict(mode="demo", sent=False, result=result, **output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--person")
    parser.add_argument("--campaign", choices=CAMPAIGNS)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path = Path(os.environ["GROWTH_REGISTER"]).resolve()
        if args.action == "init":
            path.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db:
            data = sys.stdin.buffer.read(1_048_577) if args.action == "screen" else None
            print(json.dumps(run(db, args.action, args.person, args.campaign, data), indent=2))
    except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, RecursionError, OSError):
        raise SystemExit("Check register path, initialization, synthetic ID and action arguments. No send.") from None
