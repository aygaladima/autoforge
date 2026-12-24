"""Rehearse actual lease expiry from #9 using #10 per-order ZIP requests."""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import time
import tempfile
import unittest
from zipfile import ZipFile

import artifacts
from integration import application
from production import render
from production.demo import EXAMPLES


class LeaseRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "orders.db"

    def run_worker(self, code, expected=0):
        result = subprocess.run([sys.executable, "-c", code, str(self.path)], timeout=110)
        self.assertEqual(result.returncode, expected)

    @unittest.skipUnless(os.getenv("AUTOFORGE_REAL_LEASE") == "1", "Waits for real worker leases")
    def test_unmodified_worker_recovers_without_payload(self):
        store = application(self.path)
        expected = {}
        try:
            for key, data in [
                ("pricing-v1", None),
                ("planner-v1", dict(business="Review Supply", currency="EUR")),
                ("billing-v1", dict(type="Invoice", quantity=19, unit_minor=302, reference="INV-811")),
                ("billing-v1", dict(type="Quotation", quantity=14, unit_minor=1234, reference="Q-818")),
                ("brief-v1", dict(deadline="2027-04-01", title="Review Project")),
            ]:
                fields = dict(EXAMPLES[key], **data) if data else None
                kind = "service" if fields else "product"
                order = store.create({"id":"lease-test"},kind,key,fields,output="zip")
                oid = order["id"]
                store.record_verified(dict(id=oid,order_id=oid,amount=order["amount"],
                                           currency=order["currency"],status="verified"))
                expected[oid] = render.render(oid, key, fields or {})
        finally:
            store.db.close()

        # Lose the process after claiming the queue. No clock patches, DB edits
        # or replacement fields are provided to the actual app.py worker.
        self.run_worker("""
import os, sys
from integration import application
store = application(sys.argv[1])
while store.claim():
    pass
os._exit(73)
""", 73)
        api = application(self.path)
        self.addCleanup(api.db.close)
        self.assertEqual(api.db.execute("SELECT count(*) FROM claims").fetchone()[0], 5)
        worker = subprocess.Popen([sys.executable, "app.py", "worker"],
                                  env=dict(os.environ, DB=str(self.path)))
        try:
            deadline = time.monotonic() + 600
            while any(r["status"] == "paid" for r in api.dashboard()):
                self.assertIsNone(worker.poll())
                self.assertLess(time.monotonic(), deadline)
                time.sleep(1)
            for row in api.dashboard():
                self.assertEqual((row["status"], row["attempts"]), ("ready", 2))
                oid = row["id"]
                data = api.download(oid, api.approve(oid))
                artifacts.validate("zip", data)
                with ZipFile(BytesIO(data)) as z:
                    source = next(name for name in z.namelist() if name.endswith((".fodt", ".fods")))
                    self.assertEqual(z.read(source), expected.pop(oid))
            self.assertFalse(expected)
        finally:
            worker.terminate()
            worker.wait(timeout=10)
