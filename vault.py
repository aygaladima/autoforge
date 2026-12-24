"""Authenticated streaming backup and recovery to a new private path."""
import argparse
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
                import sqlite3
                from contextlib import closing
                with closing(sqlite3.connect(output)) as db, db:
                    db.execute("INSERT OR REPLACE INTO controls VALUES('paused','1')")
            else:
                copy_database(src,snapshot)
                crypt(snapshot,output,key,False)
        os.link(output,target)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["backup","restore"])
    parser.add_argument("source")
    parser.add_argument("target")
    args = parser.parse_args()
    transfer(args.source,args.target,bytes.fromhex(secret("BACKUP_KEY")),args.mode=="restore")
