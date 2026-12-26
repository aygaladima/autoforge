from contextlib import closing
from datetime import date
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock,patch

from checks import a1, register_copy
from growth import outreach
import payments
from cryptography.exceptions import InvalidTag


class A1(unittest.TestCase):
    def setUp(self):
        self.today = date(2026,12,27)
        self.cfg = json.loads((a1.ROOT/"deploy/a1/policy.json").read_text())

    def test_locked_modes(self):
        self.assertEqual(a1.policy(self.cfg,self.today),"disabled")
        self.cfg.update(mode="private",checked=str(self.today),always_free_confirmed=True)
        self.assertEqual(a1.policy(self.cfg,self.today),"private")
        self.assertEqual(a1.policy(dict(self.cfg,mode="pre-launch"),self.today),"pre-launch")
        for change in [dict(mode="commercial"),dict(budget=1),dict(boot_gb=100),
                       dict(extra_volumes=1),dict(ram_gb=24),dict(ocpus=4),
                       dict(always_free_confirmed=False),dict(checked="2026-11-27")]:
            with self.assertRaises(PermissionError):
                a1.policy(dict(self.cfg,**change),self.today)

    def test_drafts_do_not_share_order_state(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(a1,"ETC",Path(tmp)), \
                patch.object(a1,"STATE",Path(tmp)),patch.object(a1,"run") as run,patch.dict(a1.os.environ):
            cfg = dict(self.cfg,always_free_confirmed=True,checked=str(date.today()),drafts=True)
            for mode in ("disabled","private","pre-launch"):
                Path(tmp,"policy.json").write_text(json.dumps(dict(cfg,mode=mode)))
                a1.main("drafts",None)
            self.assertEqual(run.call_count,2)
            self.assertEqual(run.call_args_list[0].args[-1],"stop")
            args = run.call_args.args
            self.assertIn("none",args)
            self.assertIn("growth.desk",args)
            self.assertNotIn("/data"," ".join(args))

    def test_register_and_independent_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"register.sqlite"
            archive=root/"20261227T010101Z.growth"
            other=root/"copy"
            other.mkdir()
            key=secrets.token_bytes(32)
            with closing(sqlite3.connect(src)) as db, db:
                outreach.initialize(db)
                db.execute("UPDATE controls SET enabled=1")
                db.execute("INSERT INTO consent VALUES('demo','withdrawn','review')")
            register_copy.transfer("backup",src,archive,key)
            a1.copy_verified(archive,other)
            with self.assertRaises(FileExistsError):
                a1.copy_verified(archive,other)
            dest=other/"register.sqlite"
            register_copy.transfer("restore",dest,other/archive.name,key)
            with closing(sqlite3.connect(dest)) as db:
                self.assertFalse(outreach.enabled(db,"global"))
                self.assertEqual(db.execute("SELECT state FROM consent").fetchone(),("withdrawn",))
            archive.write_bytes(archive.read_bytes()[:-1])
            with self.assertRaises((ValueError,InvalidTag)):
                register_copy.transfer("restore",root/"bad",archive,key)
            self.assertFalse((root/"bad").exists())

    def test_provider_allowlist(self):
        store=Mock()
        with patch("socket.socket",side_effect=AssertionError("network forbidden")):
            for name in ("bachs","paystack-live"):
                with self.assertRaises(PermissionError):
                    payments.reconcile(store,payments.adapter(name))
            with self.assertRaises(PermissionError):
                payments.adapter("untrusted")
            with self.assertRaises(PermissionError):
                payments.reconcile(store,Mock(name="paystack-test"))
        store.record_verified.assert_not_called()
