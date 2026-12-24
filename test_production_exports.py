"""Fast contract checks. Set AUTOFORGE_EXPORT_TESTS=1 for external converter tests."""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from core import Store, simulate
from growth.listings import combined_growth
from production import production
from production.exports import ROOT, check_document, check_sheet, office_parts, package
from production.review import samples


class ExportChecks(unittest.TestCase):
    def test_unbound_or_mismatched_request_never_starts_conversion(self):
        with patch("production.exports.convert") as convert:
            for name, job, order, bindings in samples():
                if not bindings:
                    continue
                fields = next(iter(bindings.values()))
                for key in [None, ("wrong", "c1", order["offer_id"]),
                            ("DEMO", "wrong", order["offer_id"]), ("DEMO", "c1", "wrong")]:
                    with self.assertRaises(ValueError, msg=name):
                        package(job, order, {} if key is None else {key: fields})
            convert.assert_not_called()

    def test_office_part_rejections(self):
        for name, data in [("../escape.xml", b"<x/>"), ("xl/vbaProject.bin", b"macro"),
                           ("_rels/.rels", b'<r><link TargetMode="External"/></r>'),
                           ("docProps/core.xml", b"<x><creator>Private</creator></x>")]:
            buf = BytesIO()
            with ZipFile(buf, "w") as archive:
                archive.writestr(name, data)
            with self.assertRaises(ValueError):
                office_parts(buf.getvalue())

    def test_unbound_services_across_independent_workers(self):
        # No process receives the correct binding. Even an otherwise valid snapshot
        # for another order must leave all jobs unavailable for download.
        worker = """
import sys
from core import Store
from growth.listings import combined_growth
from production import make_production
from production.demo import EXAMPLES
bindings = {("other", "c1", k): v for k, v in EXAMPLES.items()} if sys.argv[2] == "wrong" else {}
store = Store(sys.argv[1], combined_growth, make_production(bindings))
try:
    for _ in EXAMPLES:
        if not store.work():
            raise RuntimeError("Expected pending service")
finally:
    store.db.close()
"""
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "orders.db")
            api = Store(path, combined_growth, production)
            try:
                ids = [simulate(api, b"k" * 32, "service", offer)
                       for offer in ("brief-v1", "billing-v1", "planner-v1")]
                for mode in ("missing", "wrong", "missing"):
                    subprocess.run([sys.executable, "-c", worker, path, mode],
                                   cwd=ROOT.parent, timeout=30, check=True)
                    self.assertEqual(api.db.execute("SELECT COUNT(*) FROM files").fetchone()[0], 0)
                    for oid in ids:
                        with self.assertRaises(ValueError):
                            api.approve(oid)
                self.assertEqual(api.health()["failed"], 3)
                self.assertEqual({row["status"] for row in api.dashboard()}, {"exception"})
            finally:
                api.db.close()


@unittest.skipUnless(os.environ.get("AUTOFORGE_EXPORT_TESTS") == "1", "Optional LibreOffice test")
class OfficeRoundTrip(unittest.TestCase):
    def test_all_formats(self):
        for name, job, order, bindings in samples():
            with self.subTest(name=name):
                verify_package(self, name, package(job, order, bindings))


def verify_package(case, name, data):
    originals = {"pricing-v1": ROOT / "planner.fods", "planner-v1": ROOT / "previews/planner-v1.fods",
                 "brief-v1": ROOT / "previews/brief-v1.fodt", "quotation": ROOT / "previews/Quotation.fodt",
                 "invoice": ROOT / "previews/Invoice.fodt"}
    original = originals[name]
    sheet = original.suffix == ".fods"
    stem, ext = ("Planner", ".xlsx") if sheet else ("Document", ".docx")
    with ZipFile(BytesIO(data)) as archive:
        case.assertIsNone(archive.testzip())
        case.assertCountEqual(archive.namelist(), [stem + ext, stem + original.suffix,
                                                   stem + ".pdf", "Start here.txt"])
        case.assertEqual(archive.read(stem + original.suffix), original.read_bytes())
        case.assertEqual(archive.read("Start here.txt"), (ROOT / "GUIDE.md").read_bytes())
        case.assertTrue(archive.read(stem + ".pdf").startswith(b"%PDF-"))
        parts = office_parts(archive.read(stem + ext))
        source = ET.fromstring(original.read_bytes())
        check = check_sheet if sheet else check_document
        check(parts, source)
        if sheet:
            parts["xl/worksheets/sheet1.xml"].find(".//{*}f").text = "0"
        else:
            parts["word/document.xml"].find(".//{*}t").text = "Changed"
        with case.assertRaises(ValueError):
            check(parts, source)
