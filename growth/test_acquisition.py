import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from growth.acquisition import build, score, FIELDS
from growth.positioning import PITCH
from growth.listings import Listings
from growth.desk import USD


class Acquisition(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "review"
        self.enterContext(patch("socket.socket", side_effect=AssertionError("network")))
        build(self.folder)

    def test_assets(self):
        self.assertEqual(len(list(self.folder.glob("*.pdf"))), 13)
        listings = Listings()
        self.addCleanup(listings.store.db.close)
        for key, amount in USD.items():
            page = listings.detail(key, "test")
            copy = (self.folder / (key + ".md")).read_text()
            for text in (*PITCH[key][:4], f"USD {amount/100:.2f}"):
                self.assertIn(text, page)
                self.assertIn(text, copy)
        with self.assertRaises(FileExistsError):
            build(self.folder)

    def report(self, data):
        csv = self.folder / "cohort.csv"
        csv.write_text(",".join(FIELDS) + "\n" + data)
        return score(csv)

    def test_measurement(self):
        data = "pricing-v1,search,200,4,4,0,3,3\nplanner-v1,community,100,2,2,700,2,1"
        result = self.report(data)
        self.assertTrue(all(result["met"].values()))
        self.assertEqual(result["cohort"]["net_sales_cents"], 4500)
        self.assertEqual(result["breakdown"]["search"]["conversion_pct"], 2)
        empty = self.report("pricing-v1,search,0,0,0,0,0,0")
        self.assertIsNone(empty["cohort"]["conversion_pct"])
        self.assertIsNone(empty["met"]["satisfaction_pct"])
        for invalid in ("", data + "\n" + data, "pricing-v1,search,1,2,2,0,0,0",
                        "brief-v1,direct,1,1,1,901,0,0", "billing-v1,email@example.invalid,1,1,1,0,0,0"):
            with self.assertRaises(ValueError):
                self.report(invalid)
