"""Offline recovery checks with disposable synthetic orders."""
from contextlib import closing
import sqlite3
import os
from pathlib import Path
import tempfile
import time
import unittest

from cryptography.exceptions import InvalidTag
from core import simulate
from integration import application
from maintenance import copy_database
from production.demo import EXAMPLES
import vault


class RecoveryChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root/"source.db"
        self.archive = self.root/"copy.afb"
        self.key = os.urandom(32)

    def ready(self):
        store = application(self.source)
        self.addCleanup(store.db.close)
        oid = simulate(store,os.urandom(32),"service","brief-v1",EXAMPLES["brief-v1"])
        self.assertTrue(store.tick())
        return store, oid

    def test_empty_file_never_becomes_valid_copy(self):
        self.source.touch()
        with self.assertRaises(ValueError):
            copy_database(self.source,self.archive)
        self.assertFalse(self.archive.exists())

    def test_incomplete_or_misbound_copy(self):
        store, _ = self.ready()
        changes = ("DELETE FROM files", "DELETE FROM artifacts",
                   "UPDATE artifacts SET customer='other'", "UPDATE artifacts SET bytes=1")
        for index, sql in enumerate(changes):
            with self.subTest(sql=sql):
                invalid = self.root/f"bad-{index}.db"
                with closing(sqlite3.connect(invalid)) as db, db:
                    store.db.backup(db)
                    db.execute(sql)
                with self.assertRaises(ValueError):
                    copy_database(invalid,self.archive)
                self.assertFalse(self.archive.exists())

    def test_verify_does_not_touch_source_or_install_a_copy(self):
        store, oid = self.ready()
        grant = store.approve(oid)
        vault.transfer(self.source,self.archive,self.key)
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(vault.verify(self.archive,self.key),dict(
            verified=True,paused=True,orders=1,payments=1,jobs=1,snapshots=1,artifacts=1))
        with self.assertRaises(InvalidTag):
            vault.verify(self.archive,os.urandom(32))
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
        self.assertTrue(store.download(oid,grant))

    def test_authorized_purge_is_recoverable(self):
        store, oid = self.ready()
        store.download(oid,store.approve(oid))
        with store.db:
            store.db.execute("UPDATE artifacts SET created=1")
        store.purge(int(time.time()))
        vault.transfer(self.source,self.archive,self.key)
        self.assertEqual(vault.verify(self.archive,self.key)["artifacts"],0)
