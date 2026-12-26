"""Authenticate a separate consent register and disable automation after recovery."""
from contextlib import closing
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

from vault import crypt


def transfer(action, path, archive, key):
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z[.]growth",archive.name):
        raise ValueError("Invalid register archive")
    if action not in ("restore","backup"):
        raise ValueError("Unknown register action")
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder)
        if action == "backup":
            with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True)) as src, \
                    closing(sqlite3.connect(tmp/"snapshot")) as dest:
                src.backup(dest)
            crypt(tmp/"snapshot",archive,key,False)
        output = tmp/"restore"
        crypt(archive,output,key,True)
        with closing(sqlite3.connect(output)) as db, db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Invalid register")
            db.execute("SELECT person,state,purpose FROM consent LIMIT 1")
            db.execute("UPDATE controls SET enabled=0")
            db.execute("UPDATE drafts SET status='cancelled' WHERE status='review'")
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='pulse'").fetchone():
                # Restore must be safe even for an older register without triggers.
                db.execute("UPDATE sources SET active=0")
                db.execute("UPDATE outbox SET state='cancelled' WHERE state IN ('approved','review')")
                db.execute("DELETE FROM pulse")
        if action == "restore":
            os.link(output,path)


if __name__ == "__main__":
    os.umask(0o077)
    if Path(sys.argv[2]).name != sys.argv[2]:
        raise ValueError("Expected filename only")
    transfer(sys.argv[1],Path("/register/register.sqlite"),Path("/backup")/sys.argv[2],
             bytes.fromhex(Path("/key").read_text().strip()))
