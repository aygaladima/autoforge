"""Authenticated streaming backup and recovery to a new private path."""
import argparse
from contextlib import closing
import json
import sqlite3
import os
from pathlib import Path
import tempfile

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from access import secret
from maintenance import copy_database


def crypt(src, dst, key, decrypt):
    if len(key) != 32:
        raise ValueError("Use a 32-byte backup key")
    with open(src, "rb") as reader, open(dst, "xb", opener=lambda p,f: os.open(p,f,0o600)) as writer:
        if decrypt:
            if reader.read(4) != b"AFB1":
                raise ValueError("Unsupported backup")
            nonce = reader.read(12)
            reader.seek(-16,2)
            length = reader.tell()-16
            if length <= 0:
                raise ValueError("Truncated backup")
            cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, reader.read(16))).decryptor()
            reader.seek(16)
        else:
            length = os.fstat(reader.fileno()).st_size
            nonce = os.urandom(12)
            writer.write(b"AFB1"+nonce)
            cipher = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
        cipher.authenticate_additional_data(b"AutoForge backup v1")
        while length:
            block = reader.read(min(length, 1024**2))
            if not block:
                raise ValueError("Truncated backup")
            writer.write(cipher.update(block))
            length -= len(block)
        writer.write(cipher.finalize())
        if not decrypt:
            writer.write(cipher.tag)
        writer.flush()
        os.fsync(writer.fileno())


def transfer(src, dst, key, restore=False):
    target = Path(dst)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        output = Path(tmp)/"output"
        with tempfile.TemporaryDirectory() as private:
            snapshot = Path(private)/"snapshot"
            if restore:
                crypt(src,snapshot,key,True)
                copy_database(snapshot,output,True)
                with closing(sqlite3.connect(output)) as db, db:
                    db.execute("INSERT OR REPLACE INTO controls VALUES('paused','1')")
            else:
                copy_database(src,snapshot)
                crypt(snapshot,output,key,False)
        os.link(output,target)


def verify(src, key):
    """Exercise the actual restore path without installing a database or starting workers."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"drill.db"
        transfer(src, path, key, restore=True)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            if db.execute("""SELECT 1 WHERE
                NOT EXISTS (SELECT 1 FROM controls WHERE name='paused' AND value='1')
                OR EXISTS (SELECT 1 FROM accounts WHERE enabled)
                OR EXISTS (SELECT 1 FROM controls WHERE name LIKE 'auto.%' OR name='usd_window')
                OR EXISTS (SELECT 1 FROM sessions) OR EXISTS (SELECT 1 FROM shop_sessions)
                OR EXISTS (SELECT 1 FROM heartbeat) OR EXISTS (SELECT 1 FROM claims WHERE until!=0)
                OR EXISTS (SELECT 1 FROM files WHERE token_hash IS NOT NULL OR expires IS NOT NULL)
                """).fetchone():
                raise ValueError("Unsafe recovery state")
            return dict(verified=True, paused=True, **{
                table: db.execute("SELECT count(*) FROM "+table).fetchone()[0]
                for table in ("orders","payments","jobs","snapshots","artifacts")})


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["backup","restore","verify"])
    parser.add_argument("source")
    parser.add_argument("target",nargs="?")
    args = parser.parse_args()
    if (args.mode=="verify") != (args.target is None):
        parser.error("verify takes only a source, backup and restore require a target")
    key = bytes.fromhex(secret("BACKUP_KEY"))
    if args.mode=="verify":
        try:
            print(json.dumps(verify(args.source,key)))
        except Exception:
            raise SystemExit("Backup verification failed. Keep the original and investigate offline.") from None
    else:
        transfer(args.source,args.target,key,args.mode=="restore")
