import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import access
from growth.acquisition import FIELDS, score
from growth.dashboard import dashboard, decide, qualified
from growth.desk import USD
from growth.intake import reconcile
from growth.listings import preview
from growth.outreach import run
from integration import application
import operations
from payments import PaystackUSD
from production.portfolio import INDEX, PRODUCTS


class Portfolio(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket", side_effect=AssertionError("external transport")))
        self.store = application(":memory:")
        self.addCleanup(self.store.db.close)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        run(self.db, "init")

    def test_owner_gates_and_checkout(self):
        def items():
            return {o["id"]: o for o in operations.catalogue(self.store, [])["offers"]}
        self.assertEqual(set(items()), set(USD) - set(PRODUCTS))
        self.assertFalse(any("compare" in o for o in items().values()))
        for key in PRODUCTS:
            with self.assertRaises(PermissionError):
                preview(self.store, key)
            access.control(self.store.db, dict(role="owner", id="test"), "offer."+key, True)
        with self.assertRaises(PermissionError):
            preview(self.store, "../production/catalog.json")
        offers = items()
        self.assertEqual(set(offers), set(USD))
        for (kind, key), row in INDEX.items():
            item = offers[key]
            self.assertEqual(item["prices"], {"USD": USD[key]})
            if key in PRODUCTS:
                self.assertEqual(item["formats"], ["zip"])
            for name, _ in item["previews"]:
                self.assertTrue(preview(self.store, name).startswith(b"%PDF-"))
            if "compare" in item:
                self.assertTrue(offers[item["compare"]]["components"])
            order = dict(id="a"*32, kind=kind, offer_id=key, currency="USD",
                         amount=row["amount"], status="pending")
            body = json.loads(PaystackUSD.prepare(order, "test@example.invalid"))
            self.assertEqual(body["amount"], USD[key])
            with self.assertRaises(ValueError):
                PaystackUSD.prepare(dict(order, amount=USD[key]+1), "test@example.invalid")

    def test_current_notice_and_dashboard(self):
        key = "cash13-v1"
        ocid = "ocds-000000-TEST"
        def intake(day, status, source="contracts-finder"):
            raw = json.dumps(dict(releases=[dict(ocid=ocid, date=f"2027-01-0{day}T00:00:00Z",
                tender=dict(title="13-week cash forecast", status=status))])).encode()
            return reconcile(self.db, raw, source)["unverified_review"]
        run(self.db, "approve", campaign=key)
        run(self.db, "start")
        stamp = intake(1, "active", "synthetic")[0]["released"]
        def mark():
            decide(self.db, ocid, key, stamp, "qualified")
        with self.assertRaises(ValueError):
            mark()
        intake(1, "active")
        mark()
        mark()
        self.assertEqual(qualified(self.db), {key: 1})
        run(self.db, "stop")
        with self.assertRaises(ValueError):
            mark()
        intake(2, "cancelled")
        intake(1, "active")
        self.assertEqual(qualified(self.db), {})
        self.assertIn("unavailable", dashboard(self.db, self.store.db))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"test.csv"
            path.write_text(",".join(FIELDS)+"\ncash13-v1,search,25,5,5,100,5,4\n")
            cohort = score(path)
            with self.assertRaises(ValueError):
                dashboard(self.db, None, cohort, 24)
            html = dashboard(self.db, self.store.db, cohort, 40)
            for text in ("unverified", "59.00", "80.00%", "20.00%", "Paused", "Private fixtures"):
                self.assertIn(text, html)
