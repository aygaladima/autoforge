import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from growth.outreach import referral_enabled, run
from growth.monitor import report
from integration import application
from core import simulate


class Outreach(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "control.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        run(self.db, "init")

    @patch("socket.socket", side_effect=AssertionError("network"))
    def test_control(self, network):
        who, key = "demo-0042", "pricing-v1"
        def draft():
            return run(self.db, "draft", who, key)["result"]
        for invalid in ("", "person@example.invalid", "demo-1"):
            with self.assertRaises(ValueError):
                run(self.db, "request", invalid)
        self.assertEqual(run(self.db, "confirm", who)["result"], "blocked or duplicate")
        run(self.db, "request", who)
        run(self.db, "approve", campaign=key)
        run(self.db, "start")
        self.assertEqual(draft(), "blocked")
        run(self.db, "confirm", who)
        self.assertEqual(draft(), "owner review")
        self.assertEqual(draft(), "duplicate")
        self.assertEqual(len(run(self.db, "review")["drafts"]), 1)
        run(self.db, "withdraw", who)
        self.assertEqual(run(self.db, "review")["drafts"], [])
        run(self.db, "request", who)
        run(self.db, "confirm", who)
        self.assertEqual(draft(), "blocked")
        self.assertIn(who, run(self.db, "audit")["suppressed"])
        with patch.dict(os.environ, GROWTH_REGISTER=str(self.path)):
            self.assertTrue(referral_enabled(key))
            run(self.db, "pause", campaign=key)
            self.assertFalse(referral_enabled(key))
            run(self.db, "approve", campaign=key)
            run(self.db, "stop")
            self.assertFalse(referral_enabled(key))
        network.assert_not_called()

    def test_screen_once(self):
        raw = Path(__file__).with_name("notices.json").read_bytes()
        for expected in (1, 0):
            self.assertEqual(run(self.db, "screen", raw=raw)["added_for_review"], expected)
        self.assertEqual(len(run(self.db, "review")["opportunities"]), 1)

    def test_no_real_receipts_in_demo(self):
        store = application(":memory:")
        self.addCleanup(store.db.close)
        simulate(store, b"k" * 32)
        self.assertEqual(report(store.db)["receipts"][0]["source"], "unattributed")
        self.assertIsNone(report(store.db)["checkout_to_linked_receipt"])
        with store.db:
            store.db.execute("UPDATE providers SET provider='other'")
        self.assertEqual(report(store.db)["receipts"], [])
