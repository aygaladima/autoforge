import unittest
from copy import deepcopy
from unittest.mock import patch

from core import SAMPLES, Store
from growth.adapter import Growth, growth, sample


class Adapter(unittest.TestCase):
    def setUp(self):
        self.g = sample()
        self.store = Store(":memory:", growth=growth)
        self.addCleanup(self.store.db.close)

    def test_catalogue(self):
        for kind in ("product", "service"):
            offer = SAMPLES[kind].copy()
            self.assertEqual(self.g.offer(kind, offer["id"]), offer)
            for edit in [dict(amount=0), dict(amount=True), dict(amount=1.0),
                         dict(amount=2**63), dict(title=" "), dict(id="\x00"),
                         dict(currency="usd"), dict(secret="extra")]:
                with self.assertRaises(ValueError):
                    Growth().add(kind, dict(offer, **edit))
            with self.assertRaises(ValueError):
                self.g.add(kind, offer)
        self.g.offer("product", "p1")["amount"] = 1
        self.assertEqual(self.g.offer("product", "p1")["amount"], 500)

    def test_references(self):
        for edit in [dict(kind="service"), dict(offer_id="missing"), dict(status="approved"),
                     dict(offer_id=None), dict(kind="other"), dict(extra=True)]:
            with self.assertRaises(ValueError):
                self.g.draft(dict(SAMPLES["marketing_campaign"], id="new", **edit))
        with self.assertRaises(ValueError):
            self.g.draft({"id": "missing"})
        self.g.draft(dict(id="new", kind="service", offer_id="s1", status="draft"))
        self.g.transition("new", "approved")
        self.assertEqual(self.g.preview("new")["offer_id"], "s1")

    @patch("socket.socket", side_effect=AssertionError("network"))
    def test_campaign(self, network):
        with self.assertRaises(ValueError):
            self.g.preview("m1")
        for status in ("draft", "active"):
            with self.assertRaises(ValueError):
                self.g.transition("m1", status)
        self.g.transition("m1", "approved")
        self.assertFalse(self.g.preview("m1")["sent"])
        self.assertIsNone(self.g.preview("m1"))
        with self.assertRaises(ValueError):
            self.g.record("x", "view", "service", "s1", "campaign", "m1")
        self.g.transition("m1", "draft")
        with self.assertRaises(ValueError):
            self.g.preview("m1")
        self.assertEqual([c["status"] for c in self.g.history], ["draft", "approved", "draft"])
        self.assertEqual(len(self.g.events), 1)
        network.assert_not_called()

    def test_events(self):
        for action in ("paid", "refund", "send"):
            with self.assertRaises(ValueError):
                self.g.record("x", action, "product", "p1")
        self.assertTrue(self.g.record("x", "view", "product", "p1"))
        self.assertFalse(self.g.record("x", "view", "product", "p1"))
        with self.assertRaises(ValueError):
            self.g.record("x", "visit", "product", "p1")
        self.assertIsNone(self.g.report(self.store)["checkout_to_paid"])

    def test_journey(self):
        with self.assertRaises(ValueError):
            self.g.checkout(self.store, "service", "p1")
        self.g.transition("m1", "approved")
        oid = self.g.checkout(self.store, "product", "p1", "campaign", "m1")
        self.store.work()
        self.assertIn(oid.encode(), self.store.download(oid, self.store.approve(oid)))
        with patch("core.simulate", side_effect=ValueError), self.assertRaises(ValueError):
            self.g.checkout(self.store, "product", "p1")
        report = self.g.report(self.store)
        self.assertEqual(report["simulated_minor_units"], {"USD": 500})
        self.assertEqual(report["checkout_to_paid"], .5)
        self.assertEqual(report["breakdown"][0]["counts"]["paid"], 1)

    def test_core_handoff(self):
        fixtures = deepcopy(SAMPLES)
        records = growth(fixtures)
        records["product"][0]["title"] = "Changed"
        self.assertEqual(fixtures, SAMPLES)
        for bad in ("é", "x y", "s1\n"):
            with self.assertRaises(ValueError):
                growth(dict(fixtures, service=dict(fixtures["service"], id=bad)))
        oid = self.g.checkout(self.store, "service", "s1")
        self.assertTrue(self.store.work())
        self.assertIn(b"sample review", self.store.download(oid, self.store.approve(oid)))
        self.assertEqual(self.g.report(self.store)["simulated_minor_units"], {"USD": 900})
