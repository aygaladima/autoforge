"""Offline SQLite maintenance. Always write a private new copy."""
import argparse
import os
from pathlib import Path
import sqlite3
import tempfile

from integration import application, binding
from artifacts import validate


def copy_database(source, target, restore=False):
    """Publish a checked copy only after validation and credential revocation."""
    target = Path(target)
    if os.path.lexists(target):
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder)/"state.db"
        _copy(source, stage, restore)
        os.link(stage, target)


def _copy(source, target, restore):
    source = Path(source).resolve(strict=True)
    from contextlib import closing
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as original:
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        db = sqlite3.connect(target)
        try:
            original.backup(db)
            if db.execute("PRAGMA user_version").fetchone()[0] not in (1, 2):
                raise ValueError("Expected an initialized AutoForge database")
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
        # A missing row cannot be found by iterating metadata alone.
        if db.execute("""SELECT 1 FROM orders o
                LEFT JOIN jobs j ON j.order_id=o.id
                LEFT JOIN files f ON f.production_job_id=j.id
                LEFT JOIN artifacts a ON a.job=j.id
                WHERE (o.status IN ('ready','delivered')
                    AND (j.status IS NOT 'complete' OR f.id IS NULL OR a.job IS NULL)
                    AND NOT (o.status='delivered' AND j.status IS 'complete'
                             AND a.job IS NULL AND f.id IS NULL AND EXISTS (
                                SELECT 1 FROM audit WHERE order_id=o.id AND action='purged')))
                   OR (f.id IS NOT NULL AND (a.job IS NULL OR f.quality IS NOT 'passed'
                       OR o.status NOT IN ('ready','delivered')))
                   OR (a.job IS NOT NULL AND (a.oid IS NOT o.id OR a.customer IS NOT o.customer_id
                       OR f.content IS NULL OR a.bytes IS NOT length(f.content)))
                LIMIT 1""").fetchone():
            raise ValueError("Inconsistent artifact ownership or missing file")
        for row in db.execute("""SELECT a.*,content FROM artifacts a JOIN files ON production_job_id=job"""):
            if validate(row["ext"], row["content"]) != row["sha"]:
                raise ValueError("Corrupt artifact")
        if restore:
            with db:
                db.execute("UPDATE files SET token_hash=NULL,expires=NULL")
                db.execute("DELETE FROM heartbeat")
                db.execute("UPDATE claims SET until=0")
                db.execute("DELETE FROM shop_sessions")
                db.execute("DELETE FROM controls WHERE name LIKE 'auto.%' OR name='usd_window'")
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
