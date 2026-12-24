"""Test the integrated shop, durable Core queue and independent converter worker."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import artifacts
from core import simulate
from growth import test_web
from growth.web import Shop
from integration import application, seal
from production import delivery, render
from production.demo import EXAMPLES
from production.exports import check_document, check_sheet, check_printed_text, office_parts
from xml.etree import ElementTree as ET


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
CASES = [
    ("pricing-v1", {}), ("planner-v1", {"currency": "GBP"}),
    ("brief-v1", {"deadline": "2027-04-01"}),
    ("billing-v1", {"type": "Invoice"}), ("billing-v1", {"type": "Quotation"}),
]


class Delivery(unittest.TestCase):
    request = test_web.Web.request
    token = test_web.Web.token

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "orders.db"
        self.pool = ThreadPoolExecutor(1)
        self.addCleanup(self.pool.shutdown)

    def run_worker(self, code, expected=0):
        result = subprocess.run([sys.executable, "-c", code, str(self.path)], timeout=110)
        self.assertEqual(result.returncode, expected)

    def journey(self, bundle):
        if bundle:
            delivery.initialize(self.path)
        for key, choice in CASES:
            with self.subTest(offer=key, choice=choice):
                self.cookie = ""
                fields = dict(EXAMPLES[key], **choice) if choice else {}
                if choice.get("type") == "Invoice":
                    fields["reference"] = "I-017"
                sheet = key in ("planner-v1", "pricing-v1")
                flat = "fods" if sheet else "fodt"
                ext = "zip" if bundle else flat
                path = "/offers/" + key
                with Shop(0, True, application(self.path)) as self.shop:
                    self.shop.timeout = 3
                    page = self.request(path)
                    self.assertIn(f"One .{ext} file".encode(), page)
                    review = self.request(path, data=dict(token=self.token(path), **choice))
                    self.assertIn(f"<dd>.{ext}</dd>".encode(), review)
                    token = re.search(rb'name="token" value="([a-f0-9]+)"', review)[1].decode()
                    self.request("/confirm", 303, dict(token=token))
                    store = self.shop.store
                    oid = store.dashboard()[0]["id"]
                    if fields:
                        raw = store.db.execute("SELECT payload FROM snapshots WHERE oid=?", (oid,)).fetchone()[0]
                        self.assertEqual(json.loads(raw), fields)
                self.run_worker(CRASH, 73)
                self.run_worker(RESUME)
                with Shop(0, True, application(self.path)) as self.shop:
                    self.shop.timeout = 3
                    store = self.shop.store
                    row = store.dashboard()[0]
                    self.assertEqual((row["status"], row["attempts"]), ("ready", 2))
                    self.assertEqual(row["verified_minor_units"], store.offers[row["kind"], key]["amount"])
                    meta = store.db.execute("SELECT * FROM artifacts WHERE oid=?", (oid,)).fetchone()
                    self.assertEqual(meta["ext"], ext)
                    data = self.request("/download", data=dict(token=self.token("/order")))
                    self.assertEqual(artifacts.validate(ext, data), meta["sha"])
                    self.request("/download", 400, dict(token=self.token("/checkout")))
                    expected = render.render(oid, key, fields)
                    if bundle:
                        with ZipFile(BytesIO(data)) as z:
                            stem = "Planner" if sheet else "Document"
                            self.assertIsNone(z.testzip())
                            self.assertEqual(z.read(stem + "." + flat), expected)
                            parts = office_parts(z.read(stem + (".xlsx" if sheet else ".docx")))
                            (check_sheet if sheet else check_document)(parts, ET.fromstring(expected))
                            self.assertTrue(z.read(stem + ".pdf").startswith(b"%PDF-"))
                    else:
                        self.assertEqual(data, expected)

    def test_printed_line_wrap(self):
        check_printed_text("Invo\nice\nTotal   USD 50.00", "Invoice Total USD 50.00")
        for value in ("InvoiceTotal USD 50.00", "Invoice Total USD 50.01",
                      "Invoice Total USD", "Invoice Total USD 50.00 extra"):
            with self.assertRaises(ValueError):
                check_printed_text(value, "Invoice Total USD 50.00")

    def test_flat_restart(self):
        self.journey(False)

    @unittest.skipUnless(os.getenv("AUTOFORGE_BUNDLE_TESTS") == "1", "Requires pinned converter")
    def test_bundle_restart(self):
        self.journey(True)

    def test_invalid_snapshots_block_every_service(self):
        delivery.initialize(self.path)
        with self.assertRaises(FileExistsError):
            delivery.initialize(self.path)
        store = application(self.path)
        self.addCleanup(store.db.close)
        db = store.db
        for key, fields in EXAMPLES.items():
            for fault in ("missing", "invalid", "customer", "job", "offer", "payload"):
                with self.subTest(key=key, fault=fault):
                    oid = simulate(store, b"x"*32, "service", key, fields)
                    order = db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
                    snapshot = dict(db.execute("SELECT * FROM snapshots WHERE oid=?", (oid,)).fetchone())
                    with db:
                        db.execute("DELETE FROM snapshots WHERE oid=?", (oid,))
                        if fault != "missing":
                            if fault == "invalid":
                                snapshot["payload"] = b"{}"
                                snapshot["checksum"] = seal(order, snapshot["job"], b"{}")
                            elif fault == "payload":
                                snapshot["payload"] += b" "
                            else:
                                snapshot["service" if fault == "offer" else fault] = "wrong-" + oid
                            db.execute("""INSERT INTO snapshots VALUES(:oid,:customer,:service,:job,
                                :revision,:version,:payload,:checksum,:created)""", snapshot)
                    with patch.object(delivery, "isolated_package") as convert:
                        for _ in range(3):
                            self.assertTrue(store.work())
                        convert.assert_not_called()
                    self.assertEqual(store.dashboard()[0]["status"], "exception")
                    with self.assertRaises(ValueError):
                        store.approve(oid)
        self.assertEqual(store.health()["failed"], 18)
        for table in ("files", "artifacts"):
            self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def test_failed_conversion_never_substitutes_flat_output(self):
        delivery.initialize(self.path)
        store = application(self.path)
        self.addCleanup(store.db.close)
        oid = simulate(store, b"x"*32, "service", "brief-v1", EXAMPLES["brief-v1"])
        with patch.object(delivery, "isolated_package", side_effect=ValueError):
            for _ in range(3):
                self.assertTrue(store.work())
        with self.assertRaises(ValueError):
            store.approve(oid)
        self.assertFalse(store.db.execute("SELECT * FROM files").fetchall())

    @unittest.skipUnless(os.getenv("AUTOFORGE_REAL_LEASE") == "1", "Waits for real worker leases")
    def test_unmodified_worker_recovers_without_payload(self):
        delivery.initialize(self.path)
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
                oid = simulate(store, b"r"*32, kind, key, fields)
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
