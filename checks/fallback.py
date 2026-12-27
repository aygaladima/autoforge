"""Finite offline scheduler exercise. No commerce DB, channel credentials or transports."""
import argparse
from contextlib import closing
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time

from growth import engine
from growth.calendar_review import LAGOS
from growth.operator import action
from growth.outreach import run


def prepare(root, approved, now):
    if not approved:
        raise PermissionError("Explicit synthetic rehearsal approval required")
    root.mkdir(mode=0o700,exist_ok=False)
    with closing(sqlite3.connect(root/"fixtures.sqlite")) as db:
        engine.upgrade(db)
        # These approvals apply only to one new synthetic register.
        for cmd in (["source","demo","fixture","fixture","3600","private synthetic",str(now+86400)],
                    ["enable","demo"],["approve","followup-v1"],
                    ["schedule","followup-v1",str(datetime.fromtimestamp(now,LAGOS).weekday()),"0"],
                    ["start"]):
            action(db,cmd,now)
        with db:
            db.execute("CREATE TABLE rehearsal(start INTEGER, remaining INTEGER, due INTEGER)")
            db.execute("INSERT INTO rehearsal VALUES(?,12,?)",(now,now))


def event(root, now, stop=False):
    path = root/"fixtures.sqlite"
    if path.is_symlink() or not path.is_file():
        raise PermissionError("Missing dedicated rehearsal register")
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True)) as db:
        if stop:
            with db:
                db.execute("UPDATE rehearsal SET remaining=0")
            run(db,"stop")
            return "stopped"
        with db:
            db.execute("BEGIN IMMEDIATE")
            if (shutil.disk_usage(root).free < 256*2**20 or path.stat().st_size > 8*2**20
                    or db.execute("SELECT 1 FROM sources WHERE kind!='fixture'").fetchone()
                    or db.execute("SELECT 1 FROM sqlite_master WHERE name='orders'").fetchone()):
                raise PermissionError("Unsafe state or insufficient space")
            reserved = db.execute("""UPDATE rehearsal SET remaining=remaining-1,due=?
                WHERE remaining BETWEEN 1 AND 12 AND start<=? AND ?<start+86400 AND due<=?
                AND EXISTS (SELECT 1 FROM controls WHERE name='global' AND enabled=1)""",
                (now+300,now,now,now)).rowcount
            if not reserved:
                return "held"
            if reserved != 1:
                raise ValueError("Ambiguous budget")
        # A crash spends a slot. Atomic weekly edition IDs prevent duplicate work.
        engine.tick(db,now,offline=True)
        if not engine.health(db,now)["ok"]:
            raise RuntimeError("Inspect the private register")
        return "prepared"


def limits(folder):
    quota, period = (folder/"cpu.max").read_text().split()
    if (quota=="max" or int(quota)*10 != int(period)
            or (folder/"memory.max").read_text().strip() != str(384*2**20)
            or (folder/"memory.swap.max").read_text().strip() != "0"
            or (folder/"pids.max").read_text().strip() != "64"):
        raise PermissionError("Unenforced rehearsal limits")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("prepare","tick","stop"))
    parser.add_argument("--approve-fixtures",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    if (set(os.listdir("/sys/class/net")) != {"lo"} or any(k.startswith(
            ("ACQUISITION_", "PAYSTACK", "STRIPE", "NGN_", "GROWTH_")) for k in os.environ)):
        raise PermissionError("Use the isolated offline container")
    if args.command!="stop":
        limits(Path("/sys/fs/cgroup"))
    root=Path("/data/compact-rehearsal")
    with open(root.parent/"compact.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        now=int(time.time())
        if args.command=="prepare":
            prepare(root,args.approve_fixtures,now)
            result="initialized"
        else:
            result=event(root,now,stop=args.command=="stop")
        print(json.dumps(dict(synthetic=True,status=result,sends=0)))


if __name__=="__main__":
    main()
