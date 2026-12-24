"""Phase 4 local policy and synthetic provider checks. No network transport."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import access
from integration import application
import operations
import payments
from production.demo import EXAMPLES
import vault


class Release(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"test.db"
        self.store = application(self.path)
        self.db = self.store.db
        self.addCleanup(self.db.close)
        self.owner = dict(id="owner", role="owner")
        self.customer = access.enroll(self.db,"alice","customer","synthetic-password")
        self.prices = self.path.with_suffix(".json")
        self.enterContext(patch.dict(os.environ,NGN_PRICES_FILE=""))

    def order(self, key="brief-v1", currency="USD", provider="paystack-test"):
        order = self.store.create({"id":self.customer}, "service" if key in EXAMPLES else "product",
                                  key, EXAMPLES.get(key),currency=currency)
        oid = order["id"]
        secret = "sk_test_"+"x"*32

        def fake(req,timeout):
            if req.get_method()=="POST":
                body = json.loads(req.data)
                self.assertEqual((body["currency"],body["amount"]), (currency,order["amount"]))
                data = dict(reference=oid, authorization_url="https://checkout.paystack.com/test")
            else:
                data = dict(id=int(oid[:8],16)+1, reference=oid, amount=order["amount"],
                            currency=currency, domain="test", status="success")
            result = io.BytesIO(json.dumps(dict(status=True,data=data)).encode())
            result.status = 200
            return result

        if provider == "paystack-test":
            payments.initialize(self.store,oid,self.customer,"test@example.invalid",secret,transport=fake)
            self.assertTrue(payments.verify_reference(self.store,oid,secret,transport=fake))
            self.assertFalse(payments.verify_reference(self.store,oid,secret,transport=fake))
        else:
            self.store.record_verified(dict(id=oid,order_id=oid,amount=order["amount"],
                                            currency=currency,status="verified"),provider)
        worker = application(self.path)
        try:
            self.assertTrue(worker.tick())
        finally:
            worker.db.close()
        self.assertEqual(self.db.execute("SELECT status FROM orders WHERE id=?",(oid,)).fetchone()[0],"ready")
        return oid

    def allow(self, key="brief-v1", enabled=True):
        access.control(self.db,self.owner,"auto."+key,enabled)

    def denied(self, oid, customer=None):
        with self.assertRaises(PermissionError):
            self.store.download(oid,"",customer or self.customer, automatic=True)

    def test_owner_approval_and_isolation(self):
        oid = self.order()
        self.denied(oid)
        with self.assertRaises(PermissionError):
            access.control(self.db,dict(role="operator"),"auto.brief-v1",True)
        with self.assertRaises(ValueError):
            self.allow("p1")
        self.allow()
        self.denied(oid,"bob")
        self.allow(enabled=False)
        self.denied(oid)
        self.allow()
        access.control(self.db,self.owner,"paused",True)
        self.assertFalse(operations.releasable(self.store,oid,self.customer))
        access.control(self.db,self.owner,"paused",False)
        self.assertTrue(self.store.download(oid,"",self.customer,automatic=True))
        self.denied(oid)
        self.store.recover(oid)
        self.denied(oid)

    def test_manual_holds(self):
        self.allow()
        self.denied(self.order(provider="synthetic"))
        oid = self.order()
        with self.db:
            self.db.execute("UPDATE jobs SET attempts=2 WHERE order_id=?", (oid,))
        self.denied(oid)
        oid = self.order()
        other = self.order()
        operations.ticket(self.store,{"id":self.customer},oid,"Security incident")
        self.denied(oid)
        self.denied(other)

    def test_dispute_and_corruption(self):
        self.allow()
        oid = self.order()
        operations.ticket(self.store,{"id":self.customer},oid,"Refund or dispute")
        self.denied(oid)
        oid = self.order()
        with self.db:
            self.db.execute("UPDATE artifacts SET sha='invalid' WHERE oid=?", (oid,))
        self.denied(oid)

    def test_separate_ngn_price(self):
        os.environ["NGN_PRICES_FILE"]=str(self.prices)
        for bad in ['{"brief-v1":true}', '{"brief-v1":-1}', '{"brief-v1":2,"brief-v1":3}', '{"unknown":2}']:
            self.prices.write_text(bad)
            with self.assertRaises(ValueError):
                operations.catalogue(self.store,[])
        self.prices.write_text('{"brief-v1":12345}')
        with self.assertRaises(ValueError):
            self.store.create({"id":self.customer},"service","brief-v1",EXAMPLES["brief-v1"],currency="NGN",expected="1")
        oid = self.order(currency="NGN")
        self.allow()
        self.assertTrue(operations.releasable(self.store,oid,self.customer))
        self.prices.write_text('{"brief-v1":22222}')
        self.denied(oid)
        self.assertEqual(self.store.offers["service","brief-v1"]["amount"],900)

    def test_incident_revokes_manual_grants(self):
        oid = self.order()
        grant = self.store.approve(oid)
        ref = operations.ticket(self.store,{"id":self.customer},oid,"Security incident")
        with self.assertRaises(PermissionError):
            self.store.approve(oid)
        with self.assertRaises(PermissionError):
            self.store.download(oid,grant,self.customer)
        from cryptography.fernet import Fernet
        keyfile = self.path.with_suffix(".mfa")
        keyfile.write_bytes(Fernet.generate_key())
        self.enterContext(patch.dict(os.environ,MFA_KEY_FILE=str(keyfile)))
        staff = access.enroll(self.db,"agent","operator","synthetic-password","JBSWY3DPEHPK3PXP")
        operations.resolve(self.store,{"id":staff},ref)
        with self.assertRaises(PermissionError):
            self.store.download(oid,grant,self.customer)
        self.assertTrue(self.store.download(oid,self.store.approve(oid),self.customer))

    def test_order_retry_and_key_scope(self):
        fields = EXAMPLES["brief-v1"]
        key = "a"*32
        def order(store, customer, data):
            return store.create({"id":customer},"service","brief-v1",data,request_key=key)
        original = order(self.store,self.customer,fields)
        other = application(self.path)
        self.addCleanup(other.db.close)
        self.assertEqual(order(other,self.customer,fields),original)
        with self.assertRaises(ValueError):
            order(other,self.customer,dict(fields,title="Different project"))
        self.assertNotEqual(order(other,"bob",fields)["id"],original["id"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM snapshots").fetchone()[0],2)

    def test_restore_disables_auto(self):
        self.allow()
        archive = self.path.with_suffix(".afb")
        target = self.path.with_suffix(".restored")
        key = os.urandom(32)
        vault.transfer(self.path,archive,key)
        vault.transfer(archive,target,key,True)
        db = application(target).db
        self.addCleanup(db.close)
        self.assertFalse(db.execute("SELECT 1 FROM controls WHERE name LIKE 'auto.%'").fetchone())
