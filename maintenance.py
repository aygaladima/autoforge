"""Offline SQLite maintenance. Always write a private new copy."""
import argparse
import os
from pathlib import Path
import sqlite3

from integration import application, binding
from artifacts import validate


def copy_database(source, target, restore=False):
    source = Path(source).resolve(strict=True)
    from contextlib import closing
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as original:
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        db = sqlite3.connect(target)
        try:
            original.backup(db)
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
                    "PRAGMA foreign_key_check").fetchall():
                raise ValueError("Invalid backup")
        finally:
            db.close()
    store = application(target)
    try:
        db = store.db
        for row in db.execute("""SELECT o.*,j.id AS job FROM orders o LEFT JOIN jobs j ON o.id=j.order_id
                WHERE o.status != 'delivered' OR EXISTS(SELECT 1 FROM snapshots WHERE oid=o.id)"""):
            binding(db, row, row["job"])
        for row in db.execute("""SELECT a.*,content FROM artifacts a LEFT JOIN files ON production_job_id=job"""):
            if validate(row["ext"], row["content"]) != row["sha"]:
                raise ValueError("Corrupt artifact")
        if restore:
            with db:
                db.execute("UPDATE files SET token_hash=NULL,expires=NULL")
                db.execute("DELETE FROM heartbeat")
                db.execute("UPDATE claims SET until=0")
                db.execute("DELETE FROM shop_sessions")
                db.execute("DELETE FROM controls WHERE name LIKE 'auto.%'")
                db.execute("DELETE FROM sessions")
                db.execute("UPDATE accounts SET enabled=0")
    finally:
        store.db.close()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["backup", "restore", "purge"])
    parser.add_argument("source")
    parser.add_argument("target", help="New output path or Unix cutoff seconds for purge")
    args = parser.parse_args()
    if args.mode == "purge":
        store = application(Path(args.source).resolve(strict=True))
        store.purge(int(args.target))
        store.db.close()
    else:
        copy_database(args.source, args.target, args.mode == "restore")
