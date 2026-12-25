"""Manual Lagos editorial calendar. No background job, sender or publication."""
import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from growth.outreach import CAMPAIGNS, enabled

LAGOS = ZoneInfo("Africa/Lagos")


def execute(db, action, campaign=None, weekday=None, hour=None, *, now=None, on_edition=None):
    if action not in ("set", "remove", "due", "report"):
        raise ValueError
    if action in ("set", "remove"):
        if campaign not in CAMPAIGNS:
            raise ValueError
    elif campaign is not None:
        raise ValueError
    if action == "set":
        if weekday not in range(7) or hour not in range(24):
            raise ValueError
    elif weekday is not None or hour is not None:
        raise ValueError
    moment = (now or datetime.now(LAGOS)).astimezone(LAGOS)
    week = moment.strftime("%G-W%V")
    result = {"mode": "local editorial review", "published": False, "reviews": []}
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS calendar(offer TEXT PRIMARY KEY, weekday INTEGER, hour INTEGER)")
        db.execute("""CREATE TABLE IF NOT EXISTS editions(
            offer TEXT, week TEXT, PRIMARY KEY(offer,week))""")
        if action == "set":
            db.execute("INSERT OR REPLACE INTO calendar VALUES(?,?,?)", (campaign, weekday, hour))
        elif action == "remove":
            db.execute("DELETE FROM calendar WHERE offer=?", (campaign,))
        elif action == "due":
            for key, in db.execute("SELECT offer FROM calendar WHERE weekday=? AND hour<=? ORDER BY offer",
                                   (moment.weekday(), moment.hour)):
                if not enabled(db, "global") or not enabled(db, key):
                    continue
                if db.execute("INSERT OR IGNORE INTO editions VALUES(?,?)", (key, week)).rowcount:
                    if on_edition is not None:
                        on_edition(db, key)
                    path, title, summary = CAMPAIGNS[key]
                    result["reviews"].append(dict(offer=key, week=week, path=path, title=title, summary=summary))
                    db.execute("INSERT INTO log(action,subject,result) VALUES('edition',?,?)", (key, week))
        result["active"] = enabled(db, "global")
        result["campaigns"] = []
        for key in sorted(CAMPAIGNS):
            slot = db.execute("SELECT weekday,hour FROM calendar WHERE offer=?", (key,)).fetchone()
            drafts = dict(db.execute("SELECT status,count(*) FROM drafts WHERE campaign=? GROUP BY status", (key,)))
            count = db.execute("SELECT count(*) FROM editions WHERE offer=?", (key,)).fetchone()[0]
            result["campaigns"].append(dict(offer=key, approved=enabled(db, key), slot=slot,
                                             editions=count, drafts=drafts))
        result["consent"] = dict(db.execute("SELECT state,count(*) FROM consent GROUP BY state"))
        result["notice_matches"] = db.execute("SELECT count(*) FROM notices").fetchone()[0]
        result["search_reviews"] = db.execute(
            "SELECT count(*) FROM log WHERE action='search-review' AND result='review'").fetchone()[0]
        if action != "report":
            detail = f"{weekday} {hour}" if action == "set" else str(len(result["reviews"]))
            db.execute("INSERT INTO log(action,subject,result) VALUES(?,?,?)",
                       ("calendar-" + action, campaign or "", detail))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("set", "remove", "due", "report"))
    parser.add_argument("--campaign", choices=CAMPAIGNS)
    parser.add_argument("--weekday", type=int, choices=range(7))
    parser.add_argument("--hour", type=int, choices=range(24))
    args = parser.parse_args()
    try:
        path = Path(os.environ["GROWTH_REGISTER"]).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
            print(json.dumps(execute(db, **vars(args)), indent=2))
    except (KeyError, ValueError, sqlite3.Error, OSError):
        raise SystemExit("Check the initialized operator register and weekly slot. No dispatch.") from None
