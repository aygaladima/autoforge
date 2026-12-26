from datetime import datetime, timedelta, timezone
import sqlite3
import time
import unittest
from unittest.mock import patch

from core import simulate
from growth.calendar_review import execute
from growth.outreach import CAMPAIGNS, run
from growth.support import ESCALATE
from integration import application
import operations
import access
import pyotp
from cryptography.fernet import Fernet


class CommercialAcceptance(unittest.TestCase):
    @patch("socket.socket", side_effect=AssertionError("no network"))
    def test_calendar(self, network):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        run(db, "init")
        key = "planner-v1"
        from production.portfolio import INDEX
        self.assertEqual(set(CAMPAIGNS), {sku for _, sku in INDEX})
        monday = datetime(2027, 1, 4, 8, tzinfo=timezone.utc)
        def due(now=monday):
            return execute(db, "due", now=now)["reviews"]
        execute(db, "set", key, 0, 9)
        self.assertFalse(due())
        run(db, "start")
        self.assertFalse(due())
        run(db, "approve", campaign=key)
        self.assertFalse(due(monday - timedelta(minutes=1)))
        self.assertEqual(due()[0]["offer"], key)
        self.assertFalse(due())
        execute(db, "set", key, 1, 9)
        self.assertFalse(due(monday + timedelta(days=1)))
        later = monday + timedelta(days=8)
        run(db, "pause", campaign=key)
        self.assertFalse(due(later))
        run(db, "approve", campaign=key)
        self.assertEqual(len(due(later)), 1)
        run(db, "stop")
        self.assertFalse(due(later + timedelta(days=7)))
        report = execute(db, "report")
        self.assertFalse(report["published"])
        self.assertEqual(sum(c["editions"] for c in report["campaigns"]), 2)
        execute(db, "remove", key)
        run(db, "start")
        self.assertFalse(due(later + timedelta(days=14)))
        with self.assertRaises(ValueError):
            execute(db, "set", key, 7, 25)
        network.assert_not_called()

    def test_ticket_lifecycle(self):
        store = application(":memory:")
        db = store.db
        self.addCleanup(db.close)
        buyer = {"id": "synthetic"}
        with patch("access.secret", return_value=Fernet.generate_key()):
            staff = access.enroll(db, "operator", "operator", "synthetic-staff-only", pyotp.random_base32())
        orders = [simulate(store, b"k"*32, customer=buyer) for _ in range(2)]
        now = int(time.time())
        for topic in ESCALATE:
            with self.subTest(topic=topic):
                ref = operations.ticket(store, buyer, orders[0], topic)
                urgent = topic in ("Security incident", "Refund or dispute", "Sensitive issue")
                priority = db.execute("SELECT priority FROM tickets WHERE id=?", (ref,)).fetchone()[0]
                self.assertEqual(priority, "urgent" if urgent else "normal")
                for i, oid in enumerate(orders):
                    if urgent and (i == 0 or topic == "Security incident"):
                        with self.assertRaises(PermissionError):
                            operations.check_hold(db, oid)
                    else:
                        operations.check_hold(db, oid)
                with db:
                    db.execute("UPDATE tickets SET created=? WHERE id=?", (now-86401, ref))
                    operations.housekeeping(db, now)
                now += 61
                self.assertEqual(store.operational_health()["urgent"], 1)
                operations.resolve(store, {"id": staff}, ref)
                self.assertEqual(store.operational_health()["urgent"], 0)
                operations.check_hold(db, orders[0])
                with self.assertRaises(ValueError):
                    operations.resolve(store, {"id": staff}, ref)
