from contextlib import closing
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from urllib.parse import urlencode

from core import mock_produce
from growth.web import Shop


class Web(unittest.TestCase):
    def setUp(self):
        self.shop = Shop(0)
        self.shop.timeout = 2
        self.addCleanup(self.shop.server_close)
        self.pool = ThreadPoolExecutor(1)
        self.addCleanup(self.pool.shutdown)
        self.cookie = ""

    def request(self, path, status=200, data=None, **headers):
        def send():
            # Allow for CPU contention while the restart matrix builds containers.
            with closing(HTTPConnection(*self.shop.server_address, timeout=15)) as conn:
                conn.request("GET" if data is None else "POST", path,
                             None if data is None else urlencode(data),
                             {"Cookie": self.cookie, "Content-Type": "application/x-www-form-urlencoded", **headers})
                response = conn.getresponse()
                body = response.read()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            if response.getheader("Set-Cookie"):
                self.cookie = response.getheader("Set-Cookie").split(";")[0]
            return body

        future = self.pool.submit(send)
        self.shop.handle_request()
        return future.result()

    def token(self, path):
        return re.search(b'name="token" value="([a-f0-9]+)"', self.request(path))[1].decode()

    def test_order(self):
        self.request("/")
        self.request("/product")
        payload = dict(token=self.token("/checkout"), offer="p1")
        self.request("/checkout", 303, payload)
        self.request("/checkout", 403, payload)
        self.request("/checkout", 303, dict(payload, token=self.token("/checkout")))
        self.assertEqual(len(self.shop.store.dashboard()), 1)
        oid = self.shop.store.dashboard()[0]["id"]
        cookie, self.cookie = self.cookie, ""
        self.assertNotIn(oid.encode(), self.request("/order"))
        self.request("/download", 400, dict(token=self.token("/checkout")))
        self.cookie = cookie
        data = self.request("/download", 200, dict(token=self.token("/order")))
        self.assertEqual(data, mock_produce(dict(order_id=oid)))
        self.assertIn(b"delivered", self.request("/order"))
        self.request("/download", 400, dict(token=self.token("/checkout")))

    def test_forgery(self):
        self.request("/", 403, Host="invalid")
        self.request("/checkout", 403, dict(offer="p1"))
        token = self.token("/checkout")
        self.request("/checkout", 403, dict(token=token, offer="p1"), Origin="https://example.org")
        self.request("/checkout", 403, [("token", token), ("offer", "p1"), ("offer", "p1")])
        for fields in (dict(offer="s1"), dict(offer="p1", amount=1), dict(offer="p1", status="paid")):
            self.request("/checkout", 400, dict(fields, token=self.token("/checkout")))
        self.assertFalse(self.shop.store.dashboard())
        self.request("/admin", 404)

    def test_support(self):
        self.request("/service", 200, dict(token=self.token("/service"), material="Document", topic="Clarity"))
        for topic in ("Security incident", "Refund or dispute", "Helpful", "Compatibility"):
            self.request("/support", 200, dict(token=self.token("/support"), topic=topic))
        self.assertEqual(len(self.shop.queue), 4)
        self.assertEqual(self.shop.growth.report(self.shop.store)["actions"]["feedback"], 1)
        self.assertNotIn(b"<script>", self.request("/support", 400,
                         dict(token=self.token("/support"), topic="<script>")))
        self.request("/service", 400, dict(token=self.token("/service"), topic="Clarity", material="other"))

    def test_calculator(self):
        self.request("/tools", 400, dict(token=self.token("/tools"), cost=7, margin=0))
        self.assertIn(b"3 sales", self.request("/tools", 200,
                      dict(token=self.token("/tools"), cost=7, margin=3)))
        self.request("/product?from=calculator")
        self.assertEqual(self.shop.growth.events[-1]["source"], "calculator")

    def test_service_order(self):
        result = self.request("/service", 200, dict(token=self.token("/service"),
                              material="Document", topic="Formatting"))
        token = re.search(b'name="token" value="([a-f0-9]+)"', result)[1].decode()
        self.request("/checkout", 303, dict(token=token, offer="s1"))
        self.assertIn(b"Review", self.request("/order"))
        self.assertEqual(self.shop.queue[0]["order_id"], self.shop.store.dashboard()[0]["id"])
        data = self.request("/download", 200, dict(token=self.token("/order")))
        self.assertIn(b"sample review", data)

    def test_retry_uses_core_clock(self):
        from unittest.mock import patch
        store = self.shop.store
        with patch.object(store, "production", side_effect=ValueError("private failure")) as produce:
            token = self.token("/checkout")
            with patch("core.time.time", return_value=100):
                self.request("/checkout", 303, dict(token=token, offer="p1"))
                self.assertIn(b"Preparing", self.request("/order"))
                self.assertTrue(store.health()["worker"])
            for instant, attempts in [(104, 1), (105, 2), (114, 2), (115, 3), (125, 3)]:
                with patch("core.time.time", return_value=instant):
                    self.shop.service_actions()
                    self.assertEqual(produce.call_count, attempts)
            result = self.request("/order")
            self.assertIn(b"Contact the local operator", result)
            self.assertNotIn(b"private failure", result)
            self.assertNotIn(b"Download file", result)
        store.requeue(store.dashboard()[0]["id"])
        self.shop.service_actions()
        self.assertIn(b"Download file", self.request("/order"))
        self.assertEqual(self.shop.growth.report(store)["paid"], 1)

    def test_preferences(self):
        self.assertIn(b"setting", self.request("/preferences"))
        for choice in ("allow", "allow", "withdraw"):
            self.request("/preferences", 303, dict(token=self.token("/preferences"), choice=choice))
            self.assertEqual(b"Your pricing tip" in self.request("/preferences"), choice == "allow")
        history = next(iter(self.shop.sessions.values()))["preferences"].history
        self.assertEqual([r["allowed"] for r in history], [True, False])
        self.request("/preferences", 400, dict(token=self.token("/preferences"), choice="send"))
        self.assertFalse(self.shop.store.dashboard())
        self.assertFalse(self.shop.queue)
