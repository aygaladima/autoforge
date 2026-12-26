"""Private operations console for the acquisition register. Local host access only."""
import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import time

from growth import channels, engine, sources
from growth.calendar_review import execute, LAGOS
from growth.outreach import run


def dashboard(db, now):
    print("\nAutoForge     Acquisition     "+datetime.fromtimestamp(now, LAGOS).isoformat())
    health = engine.health(db, now)
    print("PAUSED" if health["paused"] else "ACTIVE", " · ", json.dumps(health["alerts"]))
    slots = execute(db, "report")
    print("Offer             Approval     Weekly slot (Lagos day/hour)    Editions")
    for item in slots["campaigns"]:
        print(f'{item["offer"]:18}{str(item["approved"]):13}{str(item["slot"]):32}{item["editions"]}')
    for title, sql in (
        ("Sources · name / type / URL / seconds / evidence / expiry / active / next / failures",
         "SELECT * FROM sources"),
        ("Open opportunities · domain / source / reference / offer / segment / score / reasons / decision / ID",
         """SELECT domain,source,reference,offer,segment,points,reasons,state,token FROM leads
         WHERE deadline>unixepoch() AND points>0 AND state!='dismissed' ORDER BY points DESC LIMIT 50"""),
        ("Recent jobs · UTC epoch / source / outcome / new or revised matches",
         "SELECT at,task,state,matches FROM history ORDER BY id DESC LIMIT 12"),
        ("Recent operator actions · time / action / subject / result",
         "SELECT * FROM log ORDER BY rowid DESC LIMIT 12"),
        ("Waiting list · ID / offer / status", "SELECT id,offer,state FROM contacts ORDER BY requested DESC LIMIT 50"),
        ("Enquiries · ID / offer / received", "SELECT id,offer,at FROM enquiries WHERE state='new' LIMIT 50"),
        ("Message review · ID / channel / recipient / offer / status / copy",
         """SELECT id,channel,recipient,offer,state,body FROM outbox WHERE state IN ('review','approved','uncertain')
         ORDER BY created LIMIT 50""")):
        print("\n"+title)
        for row in db.execute(sql):
            print(json.dumps(row))
    print("\nLast seven days · opted-in browsers only")
    print(json.dumps(engine.metrics(db, now-604800, now+1),indent=2))
    print("Cumulative verified live USD orders", json.dumps(engine.commerce(os.getenv("ACQUISITION_STORE"))))
    print("Reports", db.execute("SELECT period,max(end) FROM reports GROUP BY period").fetchall())


def action(db, args, now):
    cmd, *params = args
    if cmd in ("start","stop"):
        return run(db, cmd)
    if cmd in ("approve","pause"):
        return run(db, cmd, campaign=params[0])
    if cmd == "schedule":
        return execute(db, "set", params[0], int(params[1]), int(params[2]))
    if cmd == "unschedule":
        return execute(db, "remove", params[0])
    if cmd == "source":
        name, kind, url, interval, terms, expiry = params
        return sources.register(db, name, kind, url, int(interval), terms, int(expiry))
    if cmd == "report":
        if params[0] not in ("daily","weekly"):
            raise ValueError
        return [json.loads(row[0]) for row in db.execute(
            "SELECT body FROM reports WHERE period=? ORDER BY start DESC LIMIT 7", (params[0],))]
    if cmd == "message":
        return channels.decide(db, *params)
    if cmd == "dispatch":
        try:
            return channels.dispatch(db, params[0])
        except Exception:
            raise SystemExit("Dispatch unavailable or uncertain. Inspect the queue before taking further action.") from None
    if cmd == "inspect":
        category, ref = params
        sql = {"enquiry":"SELECT content FROM enquiries WHERE id=?",
               "request":"SELECT address FROM contacts WHERE id=?"}[category]
        raw = json.loads(channels.cipher().decrypt(db.execute(sql,(ref,)).fetchone()[0]))
        return raw if category=="enquiry" else raw[0]
    with db:
        db.execute("BEGIN IMMEDIATE")
        ref = params[0]
        if cmd == "enable":
            change = db.execute("""UPDATE sources SET active=1,attempts=0 WHERE name=? AND expires>?
                AND (active=0 OR attempts>=3)""", (ref,now))
        elif cmd == "disable":
            change = db.execute("UPDATE sources SET active=0 WHERE name=?", (ref,))
        elif cmd == "verify":
            # Proof reference only. Never confirm based solely on a web request.
            if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", params[1]):
                raise ValueError
            change = db.execute("""UPDATE contacts SET state='confirmed',confirmed=?,proof=?
                WHERE id=? AND state='pending' AND requested>?""", (now,params[1],ref,now-604800))
        elif cmd == "suppress":
            change = db.execute("UPDATE contacts SET state='suppressed',address=NULL WHERE id=?", (ref,))
        elif cmd == "close":
            change = db.execute("UPDATE enquiries SET state='closed',content=NULL WHERE id=?", (ref,))
        elif cmd in ("dismiss","qualify"):
            state = "dismissed" if cmd=="dismiss" else "owner-reviewed"
            change = db.execute("""UPDATE leads SET state=? WHERE token=? AND domain=? AND points>0
                AND deadline>?""", (state,ref,params[1],now))
        elif cmd == "reconcile":
            if params[1] not in ("accepted","cancelled"):
                raise ValueError
            change = db.execute("UPDATE outbox SET state=? WHERE id=? AND state='uncertain'", (params[1],ref))
        else:
            raise ValueError
        if not change.rowcount:
            raise ValueError
        db.execute("INSERT INTO log(action,subject,result) VALUES(?,?,?)", (cmd,ref,"recorded"))


HELP = """stop | start | approve OFFER | pause OFFER | schedule OFFER DAY HOUR | unschedule OFFER
source NAME fixture|rss|ocds URL SECONDS 'TERMS EVIDENCE' EXPIRY_EPOCH | enable NAME | disable NAME
qualify ID DOMAIN | dismiss ID DOMAIN | inspect request|enquiry ID | verify ID PROOF_REF
suppress ID | close ENQUIRY_ID | message ID approved|rejected | reconcile ID accepted|cancelled
report daily|weekly | refresh | quit
Dispatch is available only by explicit separate command with a matching external permit."""


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, epilog=HELP)
    parser.add_argument("command", nargs="?", default="dashboard")
    parser.add_argument("params", nargs="*")
    args = parser.parse_args()
    path = Path(os.environ["GROWTH_REGISTER"]).resolve()
    cmd = args.command
    if cmd == "restore":
        return engine.archive(args.params[0],path,True)
    if cmd == "backup":
        return engine.archive(path,args.params[0])
    if cmd == "init":
        with closing(sqlite3.connect(path)) as db:
            return engine.upgrade(db)
    path = path.resolve(strict=True)
    if cmd in ("serve","tick"):
        return engine.serve(path,cmd=="tick")
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db:
        if cmd == "health":
            status = engine.health(db, int(time.time()))
            print(json.dumps(status))
            raise SystemExit(0 if status["ok"] else 1)
        if cmd != "dashboard":
            print(json.dumps(action(db,[cmd,*args.params],int(time.time())),indent=2))
            return
        while True:
            dashboard(db,int(time.time()))
            print(HELP)
            try:
                line = shlex.split(input("AutoForge > "))
                if line and line[0]=="quit":
                    return
                if not line or line[0]=="refresh":
                    continue
                if line[0]=="dispatch":
                    raise PermissionError
                print(json.dumps(action(db,line,int(time.time())),indent=2))
            except (KeyError, ValueError, IndexError, TypeError, PermissionError, sqlite3.Error):
                print("Refused. Review command, state and approvals.")
            except EOFError:
                return


if __name__ == "__main__":
    main()
