import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet
import pyotp

import access
from core import simulate
from integration import application
import operations
import owner
import readiness


class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.key=Path(tmp.name)/"mfa"
        self.key.write_bytes(Fernet.generate_key())
        self.enterContext(patch.dict(os.environ,MFA_KEY_FILE=str(self.key),PAYSTACK_USD_TEST="",
                                     PAYSTACK_NGN_TEST="",NGN_PRICES_FILE=""))
        self.s=application(Path(tmp.name)/"db")
        self.db=self.s.db
        self.addCleanup(self.db.close)
        self.actor={"id":"staff","role":"owner"}

    def test_profile_boundary(self):
        readiness.bind_profile(self.db,False)
        with self.assertRaises(ValueError):
            readiness.bind_profile(self.db,True)
        with self.db:
            self.db.execute("DELETE FROM migrations WHERE name='demo-v1'")
        simulate(self.s,b"x"*32)
        with self.assertRaises(ValueError):
            readiness.bind_profile(self.db,True)

    def test_setup(self):
        readiness.bind_profile(self.db,True)
        with self.assertRaises(ValueError):
            readiness.bind_profile(self.db,False)
        seed=pyotp.random_base32()
        pwd="fixture-password"
        with patch("time.time",return_value=1234567890),patch("builtins.print"),patch(
            "builtins.input",side_effect=["YES","owner1","20","YES","YES"] + [""] * 8),patch(
            "owner.getpass",side_effect=[pwd,pwd,seed,pyotp.TOTP(seed).at(1234567890)]):
            owner.configure(self.s)
        self.assertTrue(self.s.paused())
        self.assertEqual([o["id"] for o in operations.catalogue(self.s,[])["offers"]],["pricing-v1"])
        self.assertEqual(self.db.execute("SELECT role FROM accounts").fetchone()[0],"owner")
        access.control(self.db,self.actor,"paused",False)
        with self.assertRaises(PermissionError):
            self.s.create({"id":"buyer"},"service","brief-v1")
        with self.assertRaises(ValueError):
            access.control(self.db,self.actor,"auto.brief-v1",True)
        access.control(self.db,self.actor,"offer.pricing-v1",False)
        self.assertFalse(self.db.execute("SELECT 1 FROM controls WHERE name LIKE 'auto.%' AND value='1'").fetchone())

    def test_emergency_and_probe(self):
        self.assertFalse(readiness.report(self.s)["ok"])
        pwd="fixture-password"
        access.enroll(self.db,"alice","customer",pwd)
        session=access.login(self.db,"alice",pwd)
        access.control(self.db,self.actor,"auto.brief-v1",True)
        oid=simulate(self.s,b"x"*32)
        self.s.tick()
        grant=self.s.approve(oid)
        with patch("readiness.shutil.disk_usage") as disk:
            disk.return_value.free=2**30
            self.assertTrue(readiness.report(self.s)["ok"])
            disk.return_value.free=0
            self.assertFalse(readiness.report(self.s)["ok"])
        owner.emergency(self.db)
        self.assertTrue(self.s.paused())
        self.assertFalse(access.identify(self.db,"Bearer "+session))
        access.control(self.db,self.actor,"paused",False)
        with self.assertRaises(PermissionError):
            self.s.download(oid,grant)

    def test_test_only(self):
        os.environ.update(PAYSTACK_USD_TEST="confirmed",PAYSTACK_FILE=str(self.key))
        with self.assertRaises(ValueError):
            owner.payments()
