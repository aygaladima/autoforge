"""HTTP confirmation to independent Core worker, using only disposable data."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core import digest
from growth import test_web
from growth.web import Shop
from integration import application


# Only the DB path is supplied. Move the first process's clock back by one
# lease so a real second process can recover immediately without editing SQL.
CRASH = """
import os, sys, time
from unittest.mock import patch
from integration import application
worker = application(sys.argv[1])
worker.prepare = lambda *args: os._exit(73)
with patch('time.time', return_value=time.time()-121):
    worker.tick()
"""
RESUME = """
import sys
from integration import application
worker = application(sys.argv[1])
if not worker.tick() or worker.tick():
    raise RuntimeError("Expected exactly one retry")
worker.db.close()
"""


class DurableCheckout(unittest.TestCase):
    request = test_web.Web.request
    token = test_web.Web.token

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "shop.db"
        self.pool = ThreadPoolExecutor(1)
        self.addCleanup(self.pool.shutdown)
        self.cookie = ""
        self.open_shop()

    def open_shop(self):
        self.shop = Shop(0, True, application(self.path))
        self.shop.timeout = 3
        self.addCleanup(self.shop.server_close)

    def review(self, key, name, value):
        path = "/offers/" + key
        token = self.token(path + "?from=guide")
        body = self.request(path, data={"token": token, name: value})
        self.assertIn(value.encode(), body)
        return re.search(rb'name="token" value="([a-f0-9]+)"', body)[1].decode()

    def test_trusted_confirmation(self):
        for field in ("customer_id", "order_id", "amount", "status", "deadline"):
            token = self.review("brief-v1", "deadline", "2027-04-01")
            self.request("/confirm", 400, {"token": token, field: "forged"})
        self.assertFalse(self.shop.store.dashboard())
        self.assertEqual(self.shop.store.db.execute("SELECT count(*) FROM snapshots").fetchone()[0], 0)

    def test_service_restart(self):
        for key, name, value in [("planner-v1", "currency", "GBP"),
                                 ("billing-v1", "type", "Invoice"),
                                 ("brief-v1", "deadline", "2027-04-01")]:
            with self.subTest(offer=key):
                self.cookie = ""
                store = self.shop.store
                before = len(store.dashboard())
                token = self.review(key, name, value)
                self.assertEqual(len(store.dashboard()), before)
                with patch.object(store, "tick", side_effect=AssertionError("inline worker")):
                    self.request("/confirm", 303, {"token": token})
                    self.shop.service_actions()
                self.request("/confirm", 403, {"token": token})
                self.assertEqual(len(store.dashboard()), before + 1)
                order = store.dashboard()[0]
                oid = order["id"]
                self.assertEqual((order["status"], order["attempts"]), ("paid", 0))
                self.assertEqual(self.shop.growth.report(store)["paid_by_source"], {"guide": 1})
                owner = self.cookie
                customer = digest(owner.split("=", 1)[1])
                snapshot = store.db.execute("SELECT * FROM snapshots WHERE oid=?", (oid,)).fetchone()
                self.assertEqual((snapshot["customer"], snapshot["service"]), (customer, key))
                self.assertEqual(json.loads(snapshot["payload"])[name], value)
                receipt = dict(store.db.execute("SELECT * FROM payments WHERE order_id=?", (oid,)).fetchone())
                self.assertFalse(store.record_verified(receipt))
                with self.assertRaises(ValueError):
                    store.record_verified(dict(receipt, amount=1))
                self.assertEqual(store.db.execute("SELECT count(*) FROM jobs WHERE order_id=?", (oid,)).fetchone()[0], 1)

                self.shop.server_close()
                for script, expected in [(CRASH, 73), (RESUME, 0)]:
                    result = subprocess.run([sys.executable, "-c", script, str(self.path)], timeout=30)
                    self.assertEqual(result.returncode, expected)
                self.open_shop()
                store = self.shop.store
                self.assertEqual(store.dashboard()[0]["attempts"], 2)
                self.assertEqual(store.db.execute("SELECT job,customer FROM artifacts WHERE oid=?",
                                                  (oid,)).fetchone()[:], (snapshot["job"], customer))
                self.cookie = ""
                self.assertNotIn(oid.encode(), self.request("/order"))
                self.request("/download", 400, dict(token=self.token("/checkout")))
                self.cookie = owner
                self.assertIn(oid.encode(), self.request("/order"))
                data = self.request("/download", data=dict(token=self.token("/order")))
                self.assertIn(value.encode(), data)
                self.assertIn(oid.encode(), data.split())
                self.assertIn(b"delivered", self.request("/order"))
                self.request("/download", 400, dict(token=self.token("/checkout")))
                self.assertFalse(store.record_verified(receipt))

    def test_session_expiry(self):
        token = self.review("billing-v1", "type", "Invoice")
        self.request("/confirm", 303, dict(token=token))
        oid = self.shop.store.dashboard()[0]["id"]
        expiry = self.shop.store.db.execute("SELECT expires FROM shop_sessions").fetchone()[0]
        self.shop.server_close()
        self.open_shop()
        with patch("growth.web.time.time", return_value=expiry + 1):
            self.request("/download", 403, dict(token=token))
            self.assertNotIn(oid.encode(), self.request("/order"))

    def test_revoked_and_mismatched_sessions(self):
        self.assertIn(b"local database", self.request("/privacy"))
        for restart in (False, True):
            with self.subTest(restart=restart):
                self.cookie = ""
                token = self.review("planner-v1", "currency", "GBP")
                self.request("/confirm", 303, dict(token=token))
                oid = self.shop.store.dashboard()[0]["id"]
                self.assertIn(oid.encode(), self.request("/order"))
                with self.shop.store.db as db:
                    if restart:
                        db.execute("UPDATE orders SET customer_id='different' WHERE id=?", (oid,))
                    else:
                        db.execute("DELETE FROM shop_sessions WHERE oid=?", (oid,))
                if restart:
                    self.shop.server_close()
                    self.open_shop()
                self.assertNotIn(oid.encode(), self.request("/order"))
                self.request("/download", 400, dict(token=self.token("/checkout")))
