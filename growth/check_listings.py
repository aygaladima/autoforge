"""Run explicitly with python -m unittest growth.check_listings on combined branches."""
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from core import SAMPLES, Store, simulate
from growth.listings import combined_growth
from production import OFFERS, production

from growth import test_web
from growth.web import Shop


class Combined(test_web.Web):
    def setUp(self):
        super().setUp()
        self.shop = Shop(0, production_demo=True)
        self.addCleanup(self.shop.server_close)

    def test_templates(self):
        for key, fields, text in [
            ("pricing-v1", {}, "Notebook"),
            ("planner-v1", {"currency": "GBP"}, "GBP"),
            ("billing-v1", {"type": "Invoice"}, "153.00"),
            ("brief-v1", {"deadline": "2027-04-01"}, "2027-04-01"),
        ]:
            self.cookie = ""
            path = "/offers/" + key
            self.request(path, 400, dict(token=self.token(path), amount=1))
            self.request(path, 303, dict(token=self.token(path), **fields))
            self.assertIn(b'href="/guide"', self.request("/order"))
            self.assertIn(b"LibreOffice", self.request("/guide"))
            data = self.request("/download", 200, dict(token=self.token("/order")))
            self.assertIn(text, "".join(ElementTree.fromstring(data).itertext()))
        self.assertEqual(self.shop.growth.report(self.shop.store)["simulated_minor_units"], {"USD": 3400})

    def test_combined_callback(self):
        original = deepcopy(SAMPLES)
        templates = deepcopy(OFFERS)
        rows = combined_growth(SAMPLES)
        self.assertEqual([len(rows[k]) for k in ("product", "service", "marketing_campaign")],
                         [2, 4, 1])
        for records in rows.values():
            for record in records:
                record["id"] = "changed"
        self.assertEqual(original, SAMPLES)
        self.assertEqual(templates, OFFERS)
        for change in ([], templates["product"] * 2, [dict(templates["product"][0], id="p1")]):
            with patch.dict(OFFERS, product=change), self.assertRaises(ValueError):
                combined_growth(SAMPLES)

    def test_worker_restart(self):
        with TemporaryDirectory() as folder:
            path = folder + "/orders.db"
            api = Store(path, growth=combined_growth, production=production)
            try:
                oid = simulate(api, b"k" * 32, "product", "pricing-v1")
                with patch.object(api, "production", side_effect=ValueError), patch("core.time.time", return_value=100):
                    self.assertTrue(api.tick())
            finally:
                api.db.close()
            worker = Store(path, growth=combined_growth, production=production)
            try:
                with patch("core.time.time", return_value=104):
                    self.assertFalse(worker.tick())
                with patch("core.time.time", return_value=105):
                    self.assertTrue(worker.tick())
                self.assertEqual(worker.dashboard()[0]["attempts"], 2)
                data = worker.download(oid, worker.approve(oid))
                self.assertIn(oid.encode(), data.split())
                self.assertIn(b"table:formula", data)
            finally:
                worker.db.close()
