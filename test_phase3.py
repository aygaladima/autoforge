import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet
from cryptography.exceptions import InvalidTag
import pyotp

import access
import payments
import vault
from core import simulate
from integration import application
from production.demo import EXAMPLES


class Readiness(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root/"data.db"
        self.s = application(self.path)
        self.db = self.s.db
        self.addCleanup(self.db.close)
        mfa = self.root/"mfa"
        mfa.write_bytes(Fernet.generate_key())
        self.enterContext(patch.dict(os.environ,MFA_KEY_FILE=str(mfa)))

    def test_mfa_and_owner(self):
        seed = pyotp.random_base32()
        pwd = "test-password-fixture"
        with self.assertRaises(ValueError):
            access.enroll(self.db,"staff","operator",pwd)
        account = access.enroll(self.db,"owner","owner",pwd,seed)
        with patch("time.time",return_value=1200):
            code = pyotp.TOTP(seed).at(1200)
            with self.assertRaises(PermissionError):
                access.login(self.db,"owner",pwd,code,customer_only=True)
            with self.assertRaises(PermissionError):
                access.login(self.db,"owner",pwd)
            auth = "Bearer "+access.login(self.db,"owner",pwd,code)
            actor = access.identify(self.db,auth)
            self.assertEqual(actor["id"],account)
            with self.assertRaises(PermissionError):
                access.login(self.db,"owner",pwd,code)
            access.control(self.db,actor,"paused",True)
            with self.assertRaises(ValueError):
                self.s.create({"id":"customer"})
            access.control(self.db,actor,"paused",False)
            with self.assertRaises(ValueError):
                access.control(self.db,actor,"live",True)
        self.assertIsNone(access.identify(self.db,auth))
        with self.assertRaises(PermissionError):
            access.control(self.db,{"role":"viewer"},"paused",True)

    def test_limits_and_paused_delivery(self):
        owner = {"role":"owner","id":"test"}
        access.control(self.db,owner,"daily_limit",1)
        oid = simulate(self.s,b"a"*32)
        with self.assertRaises(ValueError):
            simulate(self.s,b"a"*32)
        self.s.tick()
        grant = self.s.approve(oid)
        access.control(self.db,owner,"paused",True)
        with self.assertRaises(ValueError):
            self.s.download(oid,grant)
        access.control(self.db,owner,"paused",False)
        self.assertIn(oid.encode(),self.s.download(oid,grant))

    def test_lease_renewal_and_fencing(self):
        simulate(self.s,b"s"*32)
        with patch("time.time",return_value=100):
            job, owner = self.s.claim()
        with patch("time.time",return_value=210):
            self.s.renew(job,owner)
        with patch("time.time",return_value=221):
            self.assertFalse(self.s.claim())
        with patch("time.time",return_value=331):
            self.assertTrue(self.s.claim())
            with self.assertRaises(RuntimeError):
                self.s.renew(job,owner)

    def test_offline_filter(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("Linux deployment only")
        subprocess.run([sys.executable,"-c","""import conversion,socket
conversion.restrict()
try:
    socket.socket(socket.AF_INET,socket.SOCK_STREAM)
except PermissionError:
    pass
else:
    raise AssertionError('network available')
"""],check=True)

    def test_encrypted_restore(self):
        key = os.urandom(32)
        oid = simulate(self.s,b"k"*32,"service","brief-v1",EXAMPLES["brief-v1"])
        self.s.work()
        grant = self.s.approve(oid)
        archive = self.root/"backup"
        vault.transfer(self.path,archive,key)
        data = archive.read_bytes()
        self.assertNotIn(oid.encode(),data)
        recovered = self.root/"recovered.db"
        with self.assertRaises(InvalidTag):
            vault.transfer(archive,recovered,os.urandom(32),True)
        self.assertFalse(recovered.exists())
        vault.transfer(archive,recovered,key,True)
        store = application(recovered)
        self.addCleanup(store.db.close)
        self.assertTrue(store.paused())
        access.control(store.db,{"role":"owner","id":"fixture"},"paused",False)
        with self.assertRaises(PermissionError):
            store.download(oid,grant)
        self.assertIn(oid.encode(),store.download(oid,store.approve(oid)))
        archive.write_bytes(data[:-1]+bytes([data[-1]^1]))
        with self.assertRaises(InvalidTag):
            vault.transfer(archive,self.root/"bad",key,True)

    def test_paystack_usd(self):
        secret = "sk_test_"+"x"*32
        order = self.s.create({"id":"alice"},"product","pricing-v1",output="zip")
        oid = order["id"]
        event = {"reference":oid,"amount":700,"currency":"USD","status":"success","domain":"test","id":91}
        def transport(req,timeout):
            if req.get_method()=="POST":
                payload = json.loads(req.data)
                self.assertEqual((payload["amount"],payload["currency"]),(700,"USD"))
                result = dict(authorization_url="https://checkout.paystack.com/test",reference=oid)
            else:
                self.assertTrue(req.full_url.endswith("/verify/"+oid))
                result = event
            response = io.BytesIO(json.dumps(dict(status=True,data=result)).encode())
            response.status = 200
            return response
        def initialize(customer):
            return payments.initialize(self.s,oid,customer,"test@example.invalid",secret,transport=transport)
        with self.assertRaises(PermissionError):
            initialize("bob")
        self.assertTrue(initialize("alice").endswith("/test"))
        with self.assertRaises(ValueError):
            initialize("alice")
        raw = json.dumps(dict(event="charge.success",data=event)).encode()
        sig = hmac.new(secret.encode(),raw,hashlib.sha512).hexdigest()
        with self.assertRaises(PermissionError):
            payments.webhook(self.s,raw+b" ",sig,secret,transport=transport)
        event["amount"]=699
        with self.assertRaises(ValueError):
            payments.webhook(self.s,raw,sig,secret,transport=transport)
        event["amount"]=700
        event["id"]=92
        with self.assertRaises(ValueError):
            payments.webhook(self.s,raw,sig,secret,transport=transport)
        self.assertEqual(self.s.health()["queue"],0)
        event["id"]=91
        self.assertTrue(payments.webhook(self.s,raw,sig,secret,transport=transport))
        self.assertFalse(payments.verify_reference(self.s,oid,secret,transport=transport))
        self.assertEqual(self.s.health()["queue"],1)

    def test_support_ownership_and_escalation(self):
        import operations
        oid = simulate(self.s,b"K"*32,customer={"id":"alice"})
        with self.assertRaises(PermissionError):
            operations.ticket(self.s,{"id":"bob"},oid,"Download failure")
        ref = operations.ticket(self.s,{"id":"alice"},oid,"Download failure")
        with self.db:
            operations.housekeeping(self.db,int(time.time())+86401)
        self.assertEqual(self.s.operational_health()["urgent"],1)
        staff = access.enroll(self.db,"ops","operator","temporary-credential",pyotp.random_base32())
        operations.resolve(self.s,{"id":staff},ref)
        self.assertEqual(self.s.operational_health()["urgent"],0)

    def test_format_allowlist_and_failure(self):
        with self.assertRaises(ValueError):
            self.s.create({"id":"alice"},"product","pricing-v1",output="docx")
        order = self.s.create({"id":"alice"},"product","pricing-v1",output="xlsx")
        self.s.record_verified(dict(id="synthetic",order_id=order["id"],status="verified",
                                    amount=700,currency="USD"))
        def timeout(*args):
            self.assertFalse(self.db.in_transaction)
            raise TimeoutError()
        with patch("conversion.run",side_effect=timeout) as convert:
            for _ in range(3):
                self.s.work()
        self.assertEqual(convert.call_count,3)
        self.assertEqual(self.s.health()["failed"],1)
        self.assertFalse(self.db.execute("SELECT * FROM files").fetchone())

    def test_account_recovery_keeps_ownership(self):
        previous = access.enroll(self.db,"client","customer","old-private-passphrase")
        old = access.login(self.db,"client","old-private-passphrase")
        with self.db:
            self.db.execute("UPDATE accounts SET enabled=0")
        self.assertEqual(previous,access.enroll(self.db,"client","recover","new-private-passphrase"))
        self.assertIsNone(access.identify(self.db,"Bearer "+old))
        new = access.login(self.db,"client","new-private-passphrase")
        self.assertEqual(access.identify(self.db,"Bearer "+new)["id"],previous)
