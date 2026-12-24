import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from growth.outreach import run
from growth.private import build, catalogue
from growth.search_review import review


class PrivateGrowth(unittest.TestCase):
    def test_customer_build(self):
        rows = catalogue()
        self.assertEqual({key: row["ext"] for key, row in rows.items()},
                         {"pricing-v1": "fods", "planner-v1": "fods",
                          "brief-v1": "fodt", "billing-v1": "fodt"})
        self.assertEqual(dict(rows["billing-v1"]["options"])["Invoice"]["reference"], "I-017")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "assets"
            build(target)
            with self.assertRaises(FileExistsError):
                build(target)
            script = (target / "customer.js").read_text()
            self.assertIn("const localFixture = false;", script)
            self.assertNotIn("/approve/", script)
            self.assertNotIn("/simulate", script)
            conf = (target / "nginx.conf").read_text()
            customer, staff = conf.split("listen 9443")
            self.assertEqual(customer.count("location = /store"), 3)
            self.assertNotIn("/store", staff)
            self.assertIn("ssl_verify_client on", staff)

    @patch("socket.socket", side_effect=AssertionError("unexpected transport"))
    def test_search_permissions_and_deduplication(self, network):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        run(db, "init")
        origin = "https://example.invalid"
        row = dict(keys=[origin + "/learn/margin"], clicks=1, impressions=4, ctr=.25, position=2)
        def process(**changes):
            raw = json.dumps({"rows": [dict(row, **changes)]}).encode()
            return review(db, raw, origin, "2026-12")["reviews"]
        self.assertFalse(process())
        run(db, "approve", campaign="pricing-v1")
        run(db, "start")
        self.assertEqual(process()[0]["offer"], "pricing-v1")
        self.assertFalse(process())
        for invalid in (dict(clicks=5), dict(keys=["query"]), dict(ctr=.8), dict(query="extra")):
            with self.assertRaises(ValueError):
                process(**invalid)
        run(db, "stop")
        self.assertFalse(process())
        network.assert_not_called()
