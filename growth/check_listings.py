"""Run explicitly with python -m unittest growth.check_listings on combined branches."""
import re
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

    def confirm(self, path, selection):
        before = self.shop.store.dashboard()
        review = self.request(path, 200, selection)
        self.assertIn(b"Simulated total", review)
        self.assertEqual(before, self.shop.store.dashboard())
        token = re.search(b'name="token" value="([a-f0-9]+)"', review)[1].decode()
        self.request("/confirm", 303, dict(token=token))
        self.request("/confirm", 403, dict(token=token))

    def test_confirm_rejects_changes(self):
        path = "/offers/brief-v1"
        self.request("/confirm", 400, dict(token=self.token(path)))
        review = self.request(path, 200, dict(token=self.token(path), deadline="2027-04-01"))
        self.assertIn(b"2027-04-01", review)
        token = re.search(b'name="token" value="([a-f0-9]+)"', review)[1].decode()
        self.request("/confirm", 400, dict(token=token, amount=1))
        self.request("/confirm", 400, dict(token=self.token(path)))
        self.assertEqual(self.shop.store.dashboard(), [])

    def test_reviewed_price_and_format_proposals(self):
        for key, price, extension in (
            ("pricing-v1", "7.00", "fods"), ("planner-v1", "12.00", "fods"),
            ("billing-v1", "6.00", "fodt"), ("brief-v1", "9.00", "fodt"),
        ):
            path = "/offers/" + key
            name, choices = self.shop.listings.choices(key)
            selection = {name: choices[0]} if name else {}
            listing = self.request(path)
            review = self.request(path, data=dict(token=self.token(path), **selection))
            for screen in (listing, review):
                self.assertIn(("USD " + price).encode(), screen)
                self.assertIn(("." + extension).encode(), screen)
        self.assertFalse(self.shop.store.dashboard())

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
            self.confirm(path, dict(token=self.token(path), **fields))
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

    def test_discovery(self):
        from growth.workflow import discovery_paths
        descriptions = set()
        for path in discovery_paths():
            body = self.request(path)
            self.assertIn(b"noindex,nofollow", body)
            description = re.search(b'name="description" content="([^"]+)"', body)[1]
            self.assertNotIn(description, descriptions, path)
            descriptions.add(description)
        self.assertIn(b"/offers/billing-v1?from=guide", self.request("/learn/quotation-or-invoice"))
        self.request("/offers/pricing-v1?from=calculator")
        token = self.token("/offers/billing-v1?from=guide")
        self.confirm("/offers/billing-v1", dict(token=token, type="Invoice"))
        self.assertIn(b"USD 6.00", self.request("/order"))
        self.request("/support", 200, dict(token=self.token("/support"), topic="Security incident"))
        self.assertEqual(self.shop.queue[-1]["priority"], "urgent")
        self.assertEqual(self.shop.queue[-1]["offer_id"], "billing-v1")
        report = self.shop.growth.report(self.shop.store)
        self.assertEqual(report["paid_by_source"], {"guide": 1})
        self.assertEqual(report["paid_order_states"], {"ready": 1})
        self.assertEqual(report["attempts_without_receipt"], 0)

    def test_demo_assets_and_price_tool(self):
        from growth.listings import PREVIEWS
        from io import BytesIO
        from pypdf import PdfReader
        claims = {
            "pricing-v1": ("Demo Studio / USD", "366.00"),
            "planner-v1": ("Sample Paper Co / NGN", "366.00"),
            "brief-v1": ("Spring print collection", "2027-03-01"),
            "invoice": ("Invoice", "I-017", "Due", "USD 153.00"),
            "quotation": ("Quotation", "Q-017", "Valid through", "USD 153.00"),
        }
        from production.portfolio import PRODUCTS
        for key in PRODUCTS:
            for name, _ in PREVIEWS[key]:
                claims[name] = ("WORKED EXAMPLE / USD", "Version 1.0")
        self.assertEqual(set(claims), {name for rows in PREVIEWS.values() for name, _ in rows})
        for key, samples in PREVIEWS.items():
            page = self.request("/offers/" + key)
            for name, _ in samples:
                link = "/samples/" + name + ".pdf"
                self.assertIn(link.encode(), page)
                pdf = PdfReader(BytesIO(self.request(link)))
                text = " ".join(" ".join(sheet.extract_text() for sheet in pdf.pages).split())
                for claim in claims[name]:
                    self.assertIn(claim, text, name)
        self.request("/samples/../planner.fods", 404)
        path = "/tools/price"
        for cost, percent, expected in [(400, 20, b"500 minor units"), (100, 33, b"150 minor units")]:
            body = self.request(path, data=dict(token=self.token(path), cost=cost, percent=percent))
            self.assertIn(expected, body)
        self.request(path, 400, dict(token=self.token(path), cost=400, percent=100))
        self.assertFalse(self.shop.store.dashboard())
