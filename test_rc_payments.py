"""Exercise HTTP preparation, verification and the ledger without any external request."""
from contextlib import closing
from io import BytesIO
import hmac
import json
import os
import secrets
import unittest
from unittest.mock import patch

import access
from growth.desk import USD
from integration import application
import merchant
import operations
import payments
from production.demo import EXAMPLES


class PaymentRelease(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("network forbidden")))
        self.key="sk_live_"+secrets.token_hex(24)
        self.store=application(":memory:")
        self.enterContext(closing(self.store.db))
        self.buyer=access.enroll(self.store.db,"buyer","customer",secrets.token_urlsafe(24))
        self.author=dict(id="owner",role="owner")

    def test_locked_even_with_environment_values(self):
        with patch.dict(os.environ,PAYSTACK_LIVE="confirmed",PAYSTACK_USD_TEST="confirmed"):
            self.assertIsNone(merchant.live())
            with self.assertRaises(PermissionError):
                payments.initialize(self.store,"a"*32,self.buyer,"a@example.invalid",self.key)
            with self.assertRaises(PermissionError):
                payments.webhook(self.store,b"{}","0"*128,self.key)
            self.assertFalse(self.store.db.execute("SELECT 1 FROM checkout").fetchone())

    def notify(self, event, data):
        body=json.dumps(dict(event=event,data=data)).encode()
        return payments.webhook(self.store,body,hmac.digest(self.key.encode(),body,"sha512").hex(),self.key)

    def test_synthetic_production_transport(self):
        # Replace only the last HTTPS step and the credential source in this disposable test.
        calls=[]
        def respond(request):
            self.assertFalse(self.store.db.in_transaction)
            self.assertEqual(request.get_header("Authorization"),"Bearer "+self.key)
            calls.append(request.get_method())
            if request.data:
                self.assertEqual(request.full_url,"https://api.paystack.co/transaction/initialize")
                self.assertEqual(json.loads(request.data),dict(email="a@example.invalid",amount=amount,
                                                               currency="USD",reference=oid))
                data=dict(reference=oid,authorization_url="https://checkout.paystack.com/fixture")
            else:
                self.assertEqual(request.full_url,"https://api.paystack.co/transaction/verify/"+oid)
                data=receipt
            response=BytesIO(json.dumps(dict(status=True,data=data)).encode())
            response.status=response.code=200
            response.msg="OK"
            response.info=lambda:{}
            return response

        with patch("merchant.live",return_value=self.key),patch(
                "urllib.request.HTTPSHandler.https_open",side_effect=respond):
            for i,(sku,amount) in enumerate(USD.items(),1):
                for prefix in ("offer.","auto."):
                    access.control(self.store.db,self.author,prefix+sku,True)
                order=self.store.create({"id":self.buyer},"service" if sku in EXAMPLES else "product",
                                        sku,EXAMPLES.get(sku),output="zip")
                oid=order["id"]
                receipt=dict(reference=oid,amount=amount,id=i,status="success",domain="live",currency="USD")
                payments.initialize(self.store,oid,self.buyer,"a@example.invalid",self.key)
                with self.assertRaises(ValueError):
                    payments.initialize(self.store,oid,self.buyer,"a@example.invalid",self.key)
                for change in (dict(id=i+100),dict(currency="NGN"),dict(amount=amount+1),dict(domain="test")):
                    with self.assertRaises(ValueError):
                        self.notify("charge.success",dict(receipt,**change))
                with self.assertRaises(ValueError):
                    payments.verify_reference(self.store,oid,"sk_test_"+secrets.token_hex(24))
                self.assertTrue(self.notify("charge.success",receipt))
                self.assertFalse(self.notify("charge.success",receipt))
                self.assertFalse(payments.verify_reference(self.store,oid,self.key))
            self.assertEqual(calls.count("POST"),9)
            self.assertEqual(self.store.health()["queue"],9)
            self.assertEqual(self.store.db.execute("SELECT count(*) FROM payments").fetchone()[0],9)
            self.assertTrue(self.notify("charge.dispute.create",{"transaction":receipt}))
            self.assertEqual(self.store.db.execute("SELECT oid FROM payment_cases").fetchone()[0],oid)
            with self.assertRaises(PermissionError):
                operations.check_hold(self.store.db,oid)
