import hmac
import json
import tempfile
import unittest
from unittest.mock import patch

import adapters
from app import handler
from core import Store, SAMPLES, simulate

KEY = b"k" * 32


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = tmp.name + "/test.db"
        self.store = Store(self.path)
        self.addCleanup(lambda: self.store.db.close())

    def test_custom_adapters(self):
        def growth(samples):
            records = adapters.catalog(samples)
            records["service"].append(dict(samples["service"], id="extra", amount=730))
            return records

        def production(job, order):
            meta, _ = adapters.produce(job, order)
            return meta, ("Report " + order["id"]).encode()

        other = Store(self.path, growth, production)
        self.addCleanup(other.db.close)
        oid = simulate(other, KEY, "service", "extra")
        self.assertTrue(other.tick())
        self.assertEqual(other.dashboard()[0]["verified_minor_units"], 730)
        self.assertEqual(other.download(oid, other.approve(oid)), ("Report " + oid).encode())

    def test_catalog_links(self):
        records = adapters.catalog(SAMPLES)
        records["marketing_campaign"] = [dict(SAMPLES["marketing_campaign"], offer_id="ghost")]
        with self.assertRaises(ValueError):
            Store(self.path, lambda _: records)

    def test_delayed_recovery(self):
        def wrong_job(job, order):
            meta, data = adapters.produce(job, order)
            return dict(meta, production_job_id="other"), data

        self.store.production = wrong_job
        simulate(self.store, KEY)
        with patch("time.time", return_value=100):
            self.assertTrue(self.store.tick())
            self.assertFalse(self.store.tick())
            self.assertTrue(self.store.health()["worker"])
        self.store.db.close()
        self.store = Store(self.path, production=wrong_job)
        with patch("time.time", return_value=105):
            self.assertTrue(self.store.tick())
        with patch("time.time", return_value=114):
            self.assertFalse(self.store.tick())
        with patch("time.time", return_value=115):
            self.assertTrue(self.store.tick())
            self.assertEqual(self.store.health()["failed"], 1)
        with patch("time.time", return_value=131):
            self.assertFalse(self.store.health()["worker"])

    def test_legacy_schema(self):
        oid = simulate(self.store, KEY)
        with self.store.db:
            self.store.db.execute("ALTER TABLE jobs DROP COLUMN due")
            self.store.db.execute("DROP TABLE heartbeat")
            self.store.db.execute("PRAGMA user_version=1")
        self.store.db.close()
        self.store = Store(self.path)
        self.assertTrue(self.store.tick())
        self.assertIn(oid.encode(), self.store.download(oid, self.store.approve(oid)))

    def test_credentials(self):
        for viewer in ("short", "a"*32, "b"*32):
            with self.assertRaises(ValueError):
                handler(self.store, "a"*32, "b"*32, viewer)

    @patch("time.time", return_value=1000)
    def test_stripe(self, clock):
        order = self.store.create(SAMPLES["customer"])
        obj = dict(object="payment_intent", status="succeeded", livemode=False,
                   id="pi_sample", amount_received=500, currency="usd", metadata=dict(order_id=order["id"]))

        def verify(timestamp=1000, corrupt=False, **changes):
            raw = json.dumps(dict(type="payment_intent.succeeded", livemode=False,
                                  data=dict(object=dict(obj, **changes)))).encode()
            sig = hmac.digest(KEY, str(timestamp).encode()+b"."+raw, "sha256").hex()
            event = adapters.stripe_test(raw + (b" " if corrupt else b""),
                                         f"t={timestamp},v1={sig}", KEY.decode())
            return self.store.record_verified(event)

        for stamp in (699, 1301):
            with self.assertRaises(PermissionError):
                verify(stamp)
        with self.assertRaises(PermissionError):
            verify(corrupt=True)
        for changes in (dict(livemode=True), dict(amount_received=400), dict(currency="eur")):
            with self.assertRaises(ValueError):
                verify(**changes)
        self.assertTrue(verify())
        self.assertFalse(verify())
        self.assertEqual(self.store.health()["queue"], 1)
