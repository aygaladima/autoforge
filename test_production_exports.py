"""Fast contract checks. Set AUTOFORGE_EXPORT_TESTS=1 for external converter tests."""
import hashlib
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

import artifacts
from core import Store, simulate
from growth.listings import combined_growth
from production import production
from production.exports import ROOT, check_document, check_sheet, office_parts, package
from production.review import build, samples


class ExportChecks(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("AUTOFORGE_REVIEW_DIR"), "Private review files")
    def test_review_bundles(self):
        self.check_bundles(Path(os.environ["AUTOFORGE_REVIEW_DIR"]), recalculate=False)

    def check_bundles(self, folder, *, recalculate):
        checksums = []
        for name, *_ in samples():
            with self.subTest(name=name):
                path = folder / (name + ".zip")
                data = path.read_bytes()
                artifacts.validate("zip", data)
                verify_package(self, name, data, recalculate=recalculate)
                checksums.append(f"{hashlib.sha256(data).hexdigest()}  {path.name}")
        self.assertCountEqual(checksums, (folder / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(len(list(folder.glob("*.zip"))), len(checksums))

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
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "samples"
            build(folder)
            ExportChecks.check_bundles(self, folder, recalculate=True)


def verify_package(case, name, data, *, recalculate=True):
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
            if recalculate:
                verify_recalculation(case, archive.read(stem + ext))
            sheet_xml = parts["xl/worksheets/sheet1.xml"]
            for node, attribute, changed in (
                (sheet_xml.find(".//{*}row"), "hidden", "1"),
                (sheet_xml.find(".//{*}mergeCell"), "ref", "A1:B1"),
                (sheet_xml.find(".//{*}c[@r='B6']"), "t", "b"),
            ):
                saved = node.attrib.copy()
                node.set(attribute, changed)
                with case.assertRaises(ValueError):
                    check(parts, source)
                node.attrib = saved
            sheet_xml.find(".//{*}f").text = "0"
        else:
            parts["word/document.xml"].find(".//{*}t").text = "Changed"
        with case.assertRaises(ValueError):
            check(parts, source)


def verify_recalculation(case, data):
    """Change disposable copies and force Calc to compute all 13 uncached results."""
    from production.exports import convert

    value = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value"
    formula = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}formula"
    for ref, change, profit, margin, total in (
        ("B6", "30", 105, 3.5 / 7.5, 401),
        ("D6", "2", -40, -1, 256),
        ("D6", "0", -80, None, 216),
    ):
        with case.subTest(ref=ref, change=change), tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Edit.xlsx"
            with ZipFile(BytesIO(data)) as original, ZipFile(path, "w") as edited:
                for name in original.namelist():
                    raw = original.read(name)
                    if name == "xl/worksheets/sheet1.xml":
                        sheet = ET.fromstring(raw)
                        sheet.find(f".//{{*}}c[@r='{ref}']/{{*}}v").text = change
                        for cell in sheet.findall(".//{*}c"):
                            if cell.find("{*}f") is not None:
                                cell.remove(cell.find("{*}v"))
                        raw = ET.tostring(sheet)
                    edited.writestr(name, raw)
            reopened = ET.parse(convert(path, "fods"))
            results = [c for c in reopened.findall(".//{*}table-cell") if formula in c.attrib]
            case.assertEqual(len(results), 13)
            case.assertEqual(float(results[0].get(value)), profit)
            case.assertEqual(float(results[-1].get(value)), total)
            if margin is None:
                case.assertIsNone(results[1].get(value))
                case.assertFalse("".join(results[1].itertext()).strip())
            else:
                case.assertAlmostEqual(float(results[1].get(value)), margin)
