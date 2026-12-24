import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfWriter

import artifacts
from core import simulate
from integration import application, reports
from maintenance import copy_database
from payments import PaystackTest
from production.demo import EXAMPLES


def archive(items):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for name, data in items.items():
            z.writestr(name, data)
    return stream.getvalue()


class Durable(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"orders.db"
        self.api = self.open()

    def open(self, path=None):
        store = application(path or self.path)
        self.addCleanup(store.db.close)
        return store

    def service(self):
        return simulate(self.api, b"a"*32, "service", "billing-v1", EXAMPLES["billing-v1"])

    def test_all_offers(self):
        for key in ["pricing-v1", *EXAMPLES]:
            kind = "service" if key in EXAMPLES else "product"
            oid = simulate(self.api, b"b"*32, kind, key, EXAMPLES.get(key))
            payment = dict(self.api.db.execute("SELECT * FROM payments WHERE order_id=?", (oid,)).fetchone())
            self.assertFalse(self.api.record_verified(payment))
            worker = self.open()
            self.assertTrue(worker.tick())
            self.assertFalse(worker.tick())
            grant = self.api.approve(oid)
            with self.assertRaises(PermissionError):
                self.api.download(oid, grant, "wrong")
            data = self.api.download(oid, grant, "c1")
            self.assertIn(oid.encode(), data)
            self.api.recover(oid)
            self.assertEqual(self.api.download(oid, self.api.approve(oid)), data)
        self.assertEqual(len(reports(self.api)["Artifacts"]), 4)

    def test_binding(self):
        with self.assertRaises(ValueError):
            self.api.create({"id":"x"}, "service", "billing-v1", {})
        self.assertFalse(self.api.dashboard())
        oid = self.service()
        with self.assertRaises(sqlite3.IntegrityError), self.api.db:
            self.api.db.execute("UPDATE snapshots SET payload='{}'")
        with self.api.db:
            self.api.db.execute("UPDATE orders SET customer_id='wrong'")
        self.api.work()
        with self.api.db:
            self.api.db.execute("UPDATE orders SET customer_id='c1'")
            self.api.db.execute("DELETE FROM snapshots")
        self.api.work()
        self.api.work()
        self.assertEqual(self.api.dashboard()[0]["status"], "exception")
        with self.assertRaises(ValueError):
            self.api.approve(oid)

    def test_crash_and_restore(self):
        oid = self.service()
        with patch("time.time", return_value=100):
            dying = self.open()
            dying.claim()
            dying.db.close()
            self.assertFalse(self.api.work())
        backup = self.path.with_suffix(".backup")
        restored = self.path.with_suffix(".restore")
        copy_database(self.path, backup)
        copy_database(backup, restored, True)
        with patch("time.time", return_value=230), patch("production.render.check", side_effect=ValueError):
            self.assertTrue(self.open(restored).tick())
        with patch("time.time", return_value=239):
            self.assertFalse(self.open(restored).tick())
        with patch("time.time", return_value=240):
            store = self.open(restored)
            self.assertTrue(store.tick())
            self.assertIn(b"Quotation", store.download(oid, store.approve(oid)))
        store.purge(241)
        for table in ("snapshots", "files", "artifacts"):
            self.assertFalse(store.db.execute("SELECT * FROM "+table).fetchall())

    def test_expired_worker(self):
        self.service()
        with patch("time.time", return_value=100):
            self.api.claim()
        with patch("time.time", return_value=220):
            self.assertTrue(self.open().work())
        self.assertEqual(self.api.dashboard()[0]["attempts"], 2)

    def test_tamper(self):
        oid = self.service()
        self.api.work()
        with self.api.db:
            self.api.db.execute("UPDATE files SET content=X'00'")
        with self.assertRaises(PermissionError):
            self.api.download(oid, self.api.approve(oid))

    def test_formats(self):
        stream = io.BytesIO()
        pdf = PdfWriter()
        pdf.add_blank_page(width=72, height=72)
        pdf.write(stream)
        artifacts.validate("pdf", stream.getvalue())
        artifacts.validate("zip", archive({"guide.pdf":stream.getvalue()}))
        for ext, path, tag in [("xlsx","xl/workbook.xml","workbook"),("docx","word/document.xml","document")]:
            mime = artifacts.MIME[ext]
            doc = archive({path:f"<{tag}/>", "[Content_Types].xml":
                f'<Types><Override PartName="/{path}" ContentType="{mime}.main+xml"/></Types>'})
            artifacts.validate(ext, doc)
            with self.assertRaises(ValueError):
                artifacts.validate("docx" if ext=="xlsx" else "xlsx", doc)
        for name in ("../guide.txt", "/a.txt", "doc.exe", "collection.zip"):
            with self.assertRaises(ValueError):
                artifacts.validate("zip", archive({name:b"hello"}))
        with self.assertRaises(ValueError):
            artifacts.validate("pdf", b"hello")

    def test_paystack_fixture(self):
        ref = "a"*32
        order = dict(id=ref, amount=10000, currency="NGN")
        def verify(**changes):
            data = dict(id=7, domain="test", status="success", amount=10000, currency="NGN", reference=ref)
            data.update(changes)
            def transport(request, timeout):
                self.assertTrue(request.full_url.endswith("/verify/"+ref))
                response = io.BytesIO(json.dumps(dict(status=True, data=data)).encode())
                response.status = 200
                return response
            return PaystackTest().verify(order,"sk_test_"+"x"*32,transport=transport)
        self.assertEqual(verify()["order_id"], ref)
        for changes in (dict(domain="live"),dict(reference="wrong"),dict(amount=1),dict(currency="USD")):
            with self.assertRaises(ValueError):
                verify(**changes)

    def test_binary_delivery(self):
        from core import Store
        data = archive({"readme.txt": b"Sample"})
        def produce(job, order):
            return (dict(id=job["id"], production_job_id=job["id"], quality="passed"), data,
                    dict(version=1, format="zip", mime=artifacts.MIME["zip"],
                         order_id=order["id"], customer_id=order["customer_id"]))
        store = Store(":memory:", production=produce)
        self.addCleanup(store.db.close)
        oid = simulate(store, b"a"*32)
        store.work()
        self.assertEqual(store.download(oid, store.approve(oid)), data)

    def test_session_and_intake(self):
        from app import handler
        from concurrent.futures import ThreadPoolExecutor
        from http.client import HTTPConnection
        from http.server import HTTPServer
        admin = "a"*32
        server = HTTPServer(("127.0.0.1", 0), handler(self.api, admin, "b"*32, "v"*32))
        self.addCleanup(server.server_close)
        pool = ThreadPoolExecutor(1)
        self.addCleanup(pool.shutdown)
        server.timeout = 3
        def call(path, token, status, body=b"", method="POST"):
            def send():
                conn = HTTPConnection(*server.server_address, timeout=3)
                conn.request(method, path, body, {"Authorization":"Bearer "+token,
                             "X-Kind":"service","X-Offer":"billing-v1"})
                response = conn.getresponse()
                self.assertEqual(response.status, status)
                return json.load(response)
            future = pool.submit(send)
            server.handle_request()
            return future.result()

        raw = json.dumps(EXAMPLES["billing-v1"]).encode()
        viewer = call("/session","v"*32,200)["session"]
        call("/orders",viewer,403,raw)
        session = call("/session",admin,200)["session"]
        call("/orders",session,400,b'{"type":"Invoice",'+raw[1:])
        call("/orders",session,400,b" "*4097)
        result = call("/orders",session,201,raw)
        self.assertEqual(result["status"],"pending")
        self.assertFalse(self.api.tick())
        self.assertNotIn("Sample Paper",json.dumps(call("/overview",viewer,200,method="GET")))
        call("/logout",session,200)
        call("/orders",session,403,raw)
        for _ in range(10):
            call("/orders","invalid",403)
        call("/orders","invalid",429)

    def test_process_exit_after_claim(self):
        import subprocess
        import sys
        oid = self.service()
        code = """
import os, sys
from integration import application
worker = application(sys.argv[1])
worker.prepare = lambda *args: os._exit(73)
worker.tick()
"""
        result = subprocess.run([sys.executable, "-c", code, str(self.path)], timeout=30)
        self.assertEqual(result.returncode, 73)
        expiry = self.api.db.execute("SELECT until FROM claims").fetchone()[0]
        with patch("time.time", return_value=expiry-1):
            self.assertFalse(self.open().work())
        with patch("time.time", return_value=expiry):
            self.assertTrue(self.open().work())
        self.assertIn(b"Quotation", self.api.download(oid, self.api.approve(oid)))
        self.assertFalse(self.open().work())

    def test_restored_grant_revocation(self):
        oid = self.service()
        self.api.tick()
        old = self.api.approve(oid)
        backup = self.path.with_suffix(".backup")
        restored = self.path.with_suffix(".restored")
        copy_database(self.path, backup)
        copy_database(backup, restored, True)
        store = self.open(restored)
        with self.assertRaises(PermissionError):
            store.download(oid, old)
        self.assertIn(b"Quotation", store.download(oid, store.approve(oid)))
        with self.assertRaises(FileExistsError):
            copy_database(backup, restored, True)

    def test_stale_result_is_fenced(self):
        oid = self.service()
        old_prepare = self.api.prepare

        def expire(job, produce):
            result = old_prepare(job, produce)
            expiry = self.api.db.execute("SELECT until FROM claims").fetchone()[0]
            with patch("time.time", return_value=expiry):
                self.assertTrue(self.open().tick())
            return result

        with patch.object(self.api, "prepare", side_effect=expire):
            self.assertFalse(self.api.tick())
        self.assertEqual(len(reports(self.api)["Artifacts"]), 1)
        self.assertIn(b"Quotation", self.api.download(oid, self.api.approve(oid)))
