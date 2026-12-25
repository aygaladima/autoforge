from datetime import datetime
import json
import os
import sqlite3
import unittest
from unittest.mock import patch

from growth.calendar_review import LAGOS, execute
from growth.desk import OFF_FLAGS, campaign_pass, check, digest
from growth.outreach import run
from growth.fixture import transport
from integration import application
import operations
import payments


class OwnerDesk(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {name: "" for name in OFF_FLAGS}))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("external transport")))

    def test_disabled_configuration(self):
        self.assertEqual(check()["prices_cents"]["billing-v1"], 600)
        for name in OFF_FLAGS:
            with patch.dict(os.environ, {name: "configured"}), self.assertRaises(ValueError):
                check()

    def test_review_only(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        run(db, "init")
        key = "brief-v1"
        execute(db, "set", key, 0, 9)
        run(db, "approve", campaign=key)
        for person in ("demo-0001", "demo-0002", "demo-0003"):
            run(db, "request", person)
        for person in ("demo-0001", "demo-0002"):
            run(db, "confirm", person)
        run(db, "withdraw", "demo-0002")
        now = datetime(2027, 1, 4, 10, tzinfo=LAGOS)
        self.assertFalse(campaign_pass(db, now)["decisions"])
        run(db, "start")
        db.execute("""CREATE TRIGGER fail_log BEFORE INSERT ON log WHEN NEW.action='edition'
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            campaign_pass(db, now)
        self.assertFalse(db.execute("SELECT * FROM editions").fetchall())
        self.assertFalse(db.execute("SELECT * FROM drafts").fetchall())
        db.execute("DROP TRIGGER fail_log")
        result = campaign_pass(db, now)
        self.assertEqual(result["decisions"], {"owner review": 1})
        self.assertFalse(result["sent"])
        self.assertNotIn("demo-0001", json.dumps(result))
        self.assertFalse(campaign_pass(db, now)["decisions"])
        self.assertEqual(run(db, "review")["drafts"][0][0], "demo-0001")
        run(db, "stop")
        self.assertFalse(run(db, "review")["drafts"])

    def test_payment_and_ticket_snapshot(self):
        store = application(":memory:")
        db = store.db
        self.addCleanup(db.close)
        buyer = {"id": "synthetic-owner-test"}
        key = "pricing-v1"
        oid = store.create(buyer, "product", key)["id"]
        self.assertEqual(digest(db)["orders"][key]["pending"], 1)
        secret = "sk_test_" + "a"*32
        payments.initialize(store, oid, buyer["id"], "fixture@example.invalid", secret, transport=transport)
        self.assertTrue(digest(db)["attention"])
        payments.verify_reference(store, oid, secret, transport=transport)
        store.tick()
        result = digest(db)
        self.assertFalse(result["attention"])
        self.assertEqual(result["orders"][key]["test_cents"], 700)
        self.assertEqual(result["orders"][key]["ready"], 1)
        operations.ticket(store, buyer, oid, "Download failure")
        operations.ticket(store, buyer, oid, "Security incident")
        with db:
            db.execute("UPDATE payments SET amount=1")
        result = digest(db, now=10**10)
        self.assertEqual(result["exceptions"], {"reconcile_receipt": 1})
        self.assertEqual(result["orders"][key]["test_cents"], 0)
        self.assertEqual({r["priority"] for r in result["unresolved"]}, {"urgent", "overdue"})
        self.assertNotIn(oid, json.dumps(result))

    def test_notice_updates_and_pause(self):
        from growth.intake import reconcile
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        run(db, "init")
        run(db, "approve", campaign="pricing-v1")
        run(db, "start")
        def batch(day, status="active", source="synthetic"):
            release = dict(ocid="ocds-000000-DEMO", date=f"2026-12-{day}T00:00:00Z",
                           tender=dict(status=status, title="price calculator", description="discard this text"))
            raw = json.dumps(dict(releases=[release])).encode()
            return reconcile(db, raw, source)
        self.assertEqual(len(batch(10)["unverified_review"]), 1)
        self.assertEqual(batch(10)["updated"], 0)
        self.assertFalse(batch(11, "cancelled")["unverified_review"])
        self.assertFalse(batch(10)["unverified_review"])
        with self.assertRaises(ValueError):
            batch(11)
        self.assertEqual(len(batch(10, source="contracts-finder")["unverified_review"]), 1)
        run(db, "stop")
        self.assertFalse(batch(12)["unverified_review"])
        self.assertNotIn("discard this text", " ".join(db.iterdump()))
