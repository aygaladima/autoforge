"""Synthetic owner and payment checks. Never use provider credentials."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import merchant
import owner
import payments
import readiness
from integration import application, reports


class MerchantPolicy(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.key = Path(folder)/"paystack.test"
        self.policy = Path(folder)/"paystack.approval"
        self.enterContext(patch.dict(os.environ, PAYSTACK_USD_TEST="confirmed",
                          PAYSTACK_FILE=str(self.key), PAYSTACK_APPROVAL_FILE=str(self.policy),
                          PAYSTACK_NGN_TEST="", NGN_PRICES_FILE=""))
        self.secret = "sk_test_"+"z"*32
        with patch("sys.stdin.isatty",return_value=True), patch("getpass.getpass",return_value=self.secret), \
                patch("builtins.input",side_effect=["APPROVED","USD","AUTHORIZE TEST"]):
            merchant.provision(folder,1)
            with self.assertRaises(ValueError):
                merchant.provision(folder,1)

    def test_owner_switch(self):
        store=application(":memory:")
        self.addCleanup(store.db.close)
        actor=dict(role="owner",id="owner")
        self.assertIsNone(merchant.enabled(store.db))
        with self.assertRaises(PermissionError):
            merchant.select(store.db,dict(role="operator"),True)
        merchant.select(store.db,actor,True)
        self.assertEqual(merchant.enabled(store.db),self.secret)
        self.assertNotIn(merchant.window(),json.dumps(reports(store)))
        policy=json.loads(self.policy.read_text())
        policy["expires"]-=5
        self.policy.write_text(json.dumps(policy))
        self.assertIsNone(merchant.enabled(store.db))
        merchant.select(store.db,actor,True)
        owner.emergency(store.db)
        self.assertIsNone(merchant.enabled(store.db))

    def test_owner_window(self):
        self.assertEqual(self.key.stat().st_mode & 0o777,0o600)
        self.assertEqual(owner.payments(),(["USD"],{}))
        policy=json.loads(self.policy.read_text())
        for change in (dict(merchant="review"), dict(scope="live"), dict(usd=1),
                       dict(expires=int(time.time())+90000),dict(expires=int(time.time()))):
            self.policy.write_text(json.dumps(dict(policy,**change)))
            self.assertIsNone(merchant.current())

    def test_revocation_and_key_binding(self):
        self.key.chmod(0o644)
        self.assertIsNone(merchant.current())
        self.key.chmod(0o600)
        self.key.write_text(self.secret+"a")
        self.assertIsNone(merchant.current())
        self.key.write_text(self.secret)
        self.assertEqual(merchant.current(),self.secret)
        self.policy.unlink()
        self.assertIsNone(merchant.current())

    def test_network_boundary(self):
        order=dict(id="a"*32,amount=700,currency="USD")
        with patch("urllib.request.HTTPSHandler.https_open",side_effect=AssertionError("network")):
            with self.assertRaises(PermissionError):
                payments.PaystackTest().verify(dict(order,currency="NGN"),self.secret)
            os.environ["PAYSTACK_NGN_TEST"]="confirmed"
            with self.assertRaises(ValueError):
                owner.payments()
            os.environ["PAYSTACK_NGN_TEST"]=""
            self.policy.unlink()
            with self.assertRaises(PermissionError):
                payments.PaystackTest().verify(order,self.secret)

    def test_stalled_checkout(self):
        store=application(":memory:")
        self.addCleanup(store.db.close)
        oid=store.create({"id":"alice"},"product","pricing-v1")["id"]
        with self.assertRaises(TimeoutError):
            payments.initialize(store,oid,"alice","a@example.invalid",self.secret,
                                transport=unittest.mock.Mock(side_effect=TimeoutError))
        self.assertFalse(reports(store)["Payment review"])
        with store.db:
            store.db.execute("UPDATE audit SET created=datetime('now','-16 minutes')")
        self.assertEqual(reports(store)["Payment review"],[dict(oid=oid,state="initializing")])
        self.policy.unlink()
        alerts=readiness.report(store)["alerts"]
        self.assertTrue(alerts["test_window_closed"])
        self.assertEqual(alerts["payment_review"],1)
        self.assertNotIn(oid,json.dumps(alerts))
