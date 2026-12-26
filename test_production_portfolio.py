"""Check the actual v1 bytes without requiring authoring tools in production."""
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

from core import SAMPLES
from integration import REV
from production import portfolio
from production.exports import package


class Portfolio(TestCase):
    def build(self, key, **changes):
        order = dict(SAMPLES["order"], offer_id=key, amount=portfolio.PRODUCTS[key]["amount"],
                     kind="product", status="paid")
        job = dict(SAMPLES["production_job"], order_id=order["id"], attempts=1, status="running")
        return package(job, dict(order, **changes), {})

    def test_warm_workbook_checks_each_order(self):
        import conversion
        from unittest.mock import Mock
        key = "cash13-v1"
        order = dict(SAMPLES["order"], offer_id=key, amount=1200, kind="product", status="paid")
        job = dict(SAMPLES["production_job"], order_id=order["id"], attempts=1, status="running")
        renew = Mock()
        data = self.build(key)
        with patch.dict(conversion._workbooks, {key: data}, clear=True), patch(
                "conversion.subprocess.Popen", side_effect=AssertionError("Unexpected conversion")):
            self.assertEqual(conversion.run(job, order, None, "zip", renew), data)
            renew.assert_called_once_with()
            for changes in (dict(amount=700), dict(status="pending"), dict(id="another"),
                            dict(kind="service"), dict(currency="NGN")):
                with self.assertRaises(ValueError):
                    conversion.run(job, dict(order, **changes), None, "zip", renew)
            for fields, fmt in (({}, "zip"), (None, "xlsx")):
                with self.assertRaises(ValueError):
                    conversion.run(job, order, fields, fmt, renew)
            conversion._workbooks[key] = self.build("followup-v1")
            with self.assertRaises(ValueError):
                conversion.run(job, order, None, "zip", renew)
            renew.assert_called_once_with()

    def test_version_one(self):
        # Existing sealed v1 service orders must survive the catalogue addition.
        self.assertEqual(REV, "3006e47edf67da3be0423fd3acc2d988101023627831007390acf475ff59d9bd")
        for key in portfolio.PRODUCTS:
            with self.assertRaises(ValueError):
                self.build(key, amount=1)
            with self.assertRaises(ValueError):
                self.build(key, status="pending")
            with self.assertRaises(ValueError):
                portfolio.verify(key, self.build(key) + b"x")
        with patch.object(portfolio, "entries", return_value=[("Start here.txt", b"wrong")]):
            with self.assertRaises(ValueError):
                self.build("operations-v1")

    def test_contents(self):
        singles = {}
        for key, expected in (("cash13-v1", [1935, -180, 680, 735]),
                              ("reorder-v1", [4, 53, 98.5, 0]),
                              ("followup-v1", [775, 153, 350, 0])):
            with ZipFile(BytesIO(self.build(key))) as z:
                self.assertIsNone(z.testzip())
                self.assertCountEqual(z.namelist(), portfolio.MEMBERS)
                singles[key] = {n: z.read(n) for n in z.namelist()}
                self.assertTrue(all(singles[key].values()))
                formulas = []
                for name, totals in (("Working copy.xlsx", [0]*4), ("Worked example.xlsx", expected)):
                    with ZipFile(BytesIO(z.read(name))) as book:
                        self.assertIsNone(book.testzip())
                        sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
                    cells = {c.get("r"): c for c in sheet.iterfind(".//{*}c")}
                    self.assertFalse(any(c.get("t") == "e" for c in cells.values()))
                    self.assertEqual([float(cells[k+"7"].findtext("{*}v")) for k in "ACEG"], totals)
                    formulas.append({r: c.findtext("{*}f") for r, c in cells.items()
                                     if c.find("{*}f") is not None})
                self.assertEqual(formulas[0], formulas[1])
                self.assertEqual(len(formulas[0]), 56 if key == "cash13-v1" else 44)

        for key, parts in (("collections-v1", ["followup-v1", "cash13-v1"]),
                           ("operations-v1", ["followup-v1", "reorder-v1", "cash13-v1"])):
            self.assertEqual(portfolio.PRODUCTS[key]["components"], parts)
            with ZipFile(BytesIO(self.build(key))) as z:
                expected = {p+"/"+n: v for p in parts for n, v in singles[p].items()}
                self.assertCountEqual(z.namelist(), [*expected, "Start here.txt"])
                for name, data in expected.items():
                    self.assertEqual(z.read(name), data)
