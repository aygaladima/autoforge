"""Test the integrated shop, durable Core queue and independent converter worker."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import HTTPServer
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

import access
from app import handler
import artifacts
from core import SAMPLES
from growth import test_web
from growth.web import Shop
from integration import application, seal
from production import render
from production.demo import EXAMPLES
from production.exports import check_document, check_sheet, check_printed_text, office_parts, check_pdf
from xml.etree import ElementTree as ET


CRASH = """
import os, sys, time
from unittest.mock import patch
from integration import application
worker = application(sys.argv[1])
worker.prepare = worker.commercial = lambda *args: os._exit(73)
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

    def test_flat_restart(self):
        for key, choice in CASES:
            with self.subTest(offer=key, choice=choice):
                self.cookie = ""
                sheet = key in ("planner-v1", "pricing-v1")
                ext = "fods" if sheet else "fodt"
                path = "/offers/" + key
                with Shop(0, True, application(self.path)) as self.shop:
                    self.shop.timeout = 3
                    fields = self.shop.listings.requirements(key, choice) or {}
                    for name, value in choice.items():
                        self.assertEqual(fields[name], value)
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
                    self.assertEqual(data, expected)

    def test_printed_line_wrap(self):
        check_printed_text("Invo\nice\nTotal   USD 50.00", "Invoice Total USD 50.00")
        for value in ("InvoiceTotal USD 50.00", "Invoice Total USD 50.01",
                      "Invoice Total USD", "Invoice Total USD 50.00 extra"):
            with self.assertRaises(ValueError):
                check_printed_text(value, "Invoice Total USD 50.00")

    def test_invalid_snapshots_block_every_service(self):
        store = application(self.path)
        self.addCleanup(store.db.close)
        db = store.db
        for key, fields in EXAMPLES.items():
            for fault in ("missing", "invalid", "customer", "job", "offer", "payload"):
                with self.subTest(key=key, fault=fault):
                    oid = self.enqueue(store, key, fields, "zip")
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
                    with patch("conversion.run") as convert:
                        for _ in range(3):
                            self.assertTrue(store.work())
                        convert.assert_not_called()
                    self.assertEqual(store.dashboard()[0]["status"], "exception")
                    with self.assertRaises(ValueError):
                        store.approve(oid)
        self.assertEqual(store.health()["failed"], 18)
        for table in ("files", "artifacts"):
            self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def enqueue(self, store, key, fields, fmt):
        kind = "service" if key in EXAMPLES else "product"
        order = store.create({"id": "review-buyer"}, kind, key, fields, output=fmt)
        return self.pay(store, order)

    def pay(self, store, order):
        oid = order["id"]
        receipt = dict(SAMPLES["payment"], id=oid, order_id=oid, amount=order["amount"])
        self.assertTrue(store.record_verified(receipt))
        return oid

    def api_request(self, method, path, auth, status, body=None, **headers):
        def send():
            conn = HTTPConnection(*self.api.server_address, timeout=10)
            try:
                conn.request(method, path, body, {"Authorization": auth, **headers})
                response = conn.getresponse()
                raw = response.read()
                self.assertEqual(response.status, status)
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                return response.headers, raw
            finally:
                conn.close()

        result = self.pool.submit(send)
        self.api.handle_request()
        return result.result()

    def run_until(self, done, timeout=180):
        with subprocess.Popen([sys.executable, "app.py", "worker"],
                              env=dict(os.environ, DB=str(self.path))) as worker:
            try:
                end = time.monotonic() + timeout
                while not done():
                    self.assertIsNone(worker.poll())
                    self.assertLess(time.monotonic(), end, "Worker timed out")
                    time.sleep(0.1)
            finally:
                worker.terminate()
                worker.wait(timeout=10)

    @unittest.skipUnless(os.getenv("AUTOFORGE_EXPORT_TESTS") == "1", "Requires LibreOffice")
    def test_commercial_restart(self):
        store = application(self.path)
        self.addCleanup(store.db.close)
        self.api = self.enterContext(HTTPServer(("127.0.0.1", 0),
            handler(store, "a"*32, "b"*32, restricted=True)))
        self.api.timeout = 10
        buyers = []
        for name in ("review-one", "review-two"):
            password = "synthetic-review-password"
            access.enroll(store.db, name, "customer", password)
            buyers.append("Bearer " + access.login(store.db, name, password))
        expected = {}
        for index, (key, choice) in enumerate(CASES):
            buyer = buyers[index % 2]
            fields = None
            if choice:
                fields = dict(EXAMPLES[key], **choice, business="River Press")
                if key == "billing-v1":
                    fields.update(reference="Review-77", quantity=7, unit_minor=819)
            office = "xlsx" if key in ("pricing-v1", "planner-v1") else "docx"
            for fmt in ("zip", office, "pdf"):
                headers = {"X-Kind": "service" if choice else "product",
                           "X-Offer": key, "X-Format": fmt}
                body = json.dumps(fields).encode() if fields else None
                _, raw = self.api_request("POST", "/orders", buyer, 201, body, **headers)
                oid = self.pay(store, json.loads(raw))
                expected[oid] = buyer, fmt, office, render.render(oid, key, fields or {})
        # Hold the paid queue while stopping the first real worker.
        with store.db:
            store.db.execute("INSERT OR REPLACE INTO controls(name,value) VALUES('paused','1')")
        self.run_until(lambda: store.health()["worker"])
        with store.db:
            store.db.execute("DELETE FROM controls WHERE name='paused'")
        self.assertTrue(store.health()["queue"])
        self.run_worker(CRASH, 73)
        self.run_until(lambda: all(r["status"] in ("ready", "exception") for r in store.dashboard()))
        self.assertEqual(sorted(r["attempts"] for r in store.dashboard()), [1]*14 + [2])
        for oid, (buyer, fmt, office, original) in expected.items():
            with self.subTest(oid=oid, fmt=fmt):
                token = store.approve(oid)
                path = "/download/" + oid
                grant = {"X-Grant": token}
                if fmt == "zip":
                    other = buyers[1 - buyers.index(buyer)]
                    self.api_request("GET", path, other, 403, **grant)
                headers, data = self.api_request("GET", path, buyer, 200, **grant)
                self.assertEqual(headers["Content-Type"], artifacts.MIME[fmt])
                self.assertEqual(headers["Content-Disposition"], f'attachment; filename="autoforge.{fmt}"')
                self.assertEqual(int(headers["Content-Length"]), len(data))
                self.assertEqual(headers["X-Artifact-SHA256"], artifacts.validate(fmt, data))
                if fmt == "zip":
                    self.api_request("GET", path, buyer, 403, **grant)
                meta = store.db.execute("SELECT * FROM artifacts WHERE oid=?", (oid,)).fetchone()
                self.assertEqual((meta["ext"], meta["sha"]), (fmt, artifacts.validate(fmt, data)))
                self.check_files(fmt, office, original, data)
                # Operator recovery must reuse the original artifact, including ZIP metadata.
                store.recover(oid)
                replacement = {"X-Grant": store.approve(oid)}
                _, recovered = self.api_request("GET", path, buyer, 200, **replacement)
                self.assertEqual(recovered, data)
                self.assertEqual(store.db.execute(
                    "SELECT count(*) FROM artifacts WHERE oid=?", (oid,)).fetchone()[0], 1)

    def check_files(self, fmt, office, original, data):
        source = ET.fromstring(original)
        sheet = office == "xlsx"
        if fmt == "zip":
            stem, ext = ("Planner", "fods") if sheet else ("Document", "fodt")
            with ZipFile(BytesIO(data)) as archive:
                self.assertIsNone(archive.testzip())
                self.assertCountEqual(archive.namelist(),
                                      [stem+"."+e for e in (ext, office, "pdf")] + ["Start here.txt"])
                self.assertEqual(archive.read(stem+"."+ext), original)
                self.assertEqual(archive.read("Start here.txt"), Path("production/GUIDE.md").read_bytes())
                for kind in (office, "pdf"):
                    self.check_files(kind, office, original, archive.read(stem+"."+kind))
        elif fmt == "pdf":
            path = self.path.with_suffix(".pdf")
            path.write_bytes(data)
            check_pdf(path, source)
        else:
            (check_sheet if sheet else check_document)(office_parts(data), source)
