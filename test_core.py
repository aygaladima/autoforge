import hmac
import json
import tempfile
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from unittest.mock import patch

from app import handler
from core import SAMPLES, Store, simulate

KEY = b'p' * 32
ADMIN = 'a' * 32


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = tmp.name + "/state.db"
        self.store = Store(self.path)
        self.addCleanup(lambda: self.store.db.close())

    def test_webhook(self):
        order = self.store.create(SAMPLES["customer"])
        event = dict(SAMPLES["payment"], order_id=order["id"])

        def pay(**updates):
            raw = json.dumps(dict(event, **updates)).encode()
            return self.store.webhook(raw, hmac.digest(KEY, raw, "sha256").hex(), KEY)

        with self.assertRaises(PermissionError):
            self.store.webhook(b'{}', "bad", KEY)
        for change in [dict(amount=1), dict(currency="GBP"), dict(status="rejected")]:
            with self.assertRaises(ValueError):
                pay(**change)
        self.assertFalse(self.store.work())
        self.assertTrue(pay())
        self.assertFalse(pay())
        with self.assertRaises(ValueError):
            pay(id="another")
        self.assertTrue(self.store.work())
        self.assertFalse(self.store.work())

    def test_recovery(self):
        oid = simulate(self.store, KEY)
        self.store.db.close()
        self.store = Store(self.path)
        for _ in range(3):
            self.assertTrue(self.store.work(lambda job: b"corrupt"))
        self.assertFalse(self.store.work())
        self.assertEqual(self.store.dashboard()[0]["status"], "exception")
        with self.assertRaises(ValueError):
            self.store.approve(oid)
        self.store.requeue(oid)
        self.store.work()
        token = self.store.approve(oid)
        with patch("core.time.time", return_value=4000000000), self.assertRaises(PermissionError):
            self.store.download(oid, token)
        with self.assertRaises(PermissionError):
            self.store.download("other", token)
        new = self.store.approve(oid)
        with self.assertRaises(PermissionError):
            self.store.download(oid, token)
        self.assertIn(oid.encode(), self.store.download(oid, new))
        with self.assertRaises(PermissionError):
            self.store.download(oid, new)

    def test_http(self):
        server = HTTPServer(("127.0.0.1", 0), handler(self.store, ADMIN, KEY.decode()))
        self.addCleanup(server.server_close)

        def request(method, path, status, token=ADMIN):
            conn = HTTPConnection(*server.server_address, timeout=3)
            conn.request(method, path, headers={"Authorization": "Bearer " + token})
            response = conn.getresponse()
            self.assertEqual(response.status, status)
            return json.loads(response.read())

        from concurrent.futures import ThreadPoolExecutor
        server.timeout = 3
        with ThreadPoolExecutor(1) as pool:
            def call(*args):
                future = pool.submit(request, *args)
                server.handle_request()
                return future.result()

            call("GET", "/", 403, "bad")
            oid = call("POST", "/simulate", 201)["id"]
            self.store.work()
            token = call("POST", "/approve/" + oid, 200)["token"]
            call("GET", "/download/" + oid, 403)
            call("GET", "/download/" + oid, 200, token)
            call("GET", "/download/" + oid, 403, token)
            self.assertEqual(call("GET", "/", 200)[0]["status"], "delivered")

    def test_restore(self):
        oid = simulate(self.store, KEY)
        self.store.work()
        token = self.store.approve(oid)
        restored = Store(self.path + ".backup")
        self.addCleanup(restored.db.close)
        self.store.db.backup(restored.db)
        self.assertEqual(restored.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertFalse(restored.db.execute("PRAGMA foreign_key_check").fetchall())
        with restored.db:
            restored.db.execute("UPDATE files SET token_hash=NULL")
        with self.assertRaises(PermissionError):
            restored.download(oid, token)
        self.assertIn(oid.encode(), restored.download(oid, restored.approve(oid)))
