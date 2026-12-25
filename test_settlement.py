"""Synthetic provider notices only. No provider transport."""
import hmac
import json
from pathlib import Path
import secrets
import tempfile
import unittest

import access
from integration import application
import operations
import payments
import readiness
import settlement


class Settlement(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"state.db"
        self.store = application(self.path)
        self.db = self.store.db
        self.addCleanup(self.db.close)
        buyer = access.enroll(self.db,"buyer","customer",secrets.token_urlsafe(25))
        self.actor = dict(id="staff",role="owner")
        with self.db:
            self.db.execute("INSERT INTO accounts(id,login,role) VALUES('staff','staff','owner')")
        self.order = self.store.create({"id":buyer},"product","pricing-v1")
        self.oid = self.order["id"]
        self.secret = "sk_test_"+secrets.token_hex(24)
        with self.db:
            self.db.execute("INSERT INTO checkout VALUES(?,'paystack-test','pending')",(self.oid,))
        self.store.record_verified(dict(id="paystack-test-51",order_id=self.oid,status="verified",
                                        amount=700,currency="USD"),"paystack-test")
        access.control(self.db,self.actor,"auto.pricing-v1",True)

    def send(self, topic, transaction, bad=False):
        raw=json.dumps(dict(event=topic,data=dict(id=4,domain="test",transaction=transaction))).encode()
        sig=hmac.digest(self.secret.encode(),raw,"sha512").hex()
        return payments.webhook(self.store,raw,"bad" if bad else sig,self.secret)

    def case(self):
        return self.db.execute("SELECT id FROM payment_cases").fetchone()[0]

    def test_refund(self):
        self.assertTrue(self.store.tick())
        grant=self.store.approve(self.oid)
        with self.assertRaises(PermissionError):
            self.send("refund.processed",51,True)
        self.assertTrue(self.send("refund.processed",51))
        self.assertFalse(self.send("refund.processed",51))
        self.assertEqual(readiness.report(self.store)["alerts"]["payment_review"],1)
        with self.assertRaises(PermissionError):
            self.store.download(self.oid,grant)
        with self.assertRaises(ValueError):
            settlement.decide(self.store,self.actor,self.case(),"cleared",self.oid)
        settlement.decide(self.store,self.actor,self.case(),"refunded",self.oid)
        again=application(self.path)
        self.addCleanup(again.db.close)
        with self.assertRaises(PermissionError):
            again.approve(self.oid)
        self.assertFalse(self.send("refund.processed",51))

    def test_dispute(self):
        self.send("charge.dispute.create",dict(reference=self.oid,id=51))
        self.assertFalse(self.store.tick())
        with self.assertRaises(PermissionError):
            settlement.decide(self.store,dict(role="operator"),self.case(),"cleared",self.oid)
        with self.assertRaises(ValueError):
            settlement.decide(self.store,self.actor,self.case(),"cleared","wrong")
        settlement.decide(self.store,self.actor,self.case(),"cleared",self.oid)
        self.assertTrue(self.store.tick())
        self.assertFalse(operations.releasable(self.store,self.oid,self.order["customer_id"]))
        self.assertTrue(self.store.approve(self.oid))

    def test_mismatch_pauses_and_blocks_even_if_resumed(self):
        self.send("refund.pending",dict(reference=self.oid,id=52))
        self.assertTrue(self.store.paused())
        access.control(self.db,self.actor,"paused",False)
        self.assertFalse(self.store.tick())
        settlement.decide(self.store,self.actor,self.case(),"lost",self.oid)
        self.assertFalse(self.store.tick())

    def test_live_contract_offline_only(self):
        provider=payments.PaystackUSD()
        self.assertEqual(json.loads(provider.prepare(self.order,"a@example.invalid"))["amount"],700)
        with self.assertRaises(ValueError):
            provider.prepare(dict(self.order,currency="NGN"),"a@example.invalid")
        raw=json.dumps(dict(status=True,data=dict(domain="live",status="success",id=1,
                       amount=700,currency="USD",reference=self.oid))).encode()
        self.assertEqual(provider.inspect_lookup(self.order,raw)["usd_cents"],700)
        with self.assertRaises(PermissionError):
            payments.reconcile(self.store,provider)
        with self.assertRaises(PermissionError):
            self.store.record_verified(payments.verified_receipt(self.order,raw,"live"))
