"""Run explicitly with python -m unittest growth.check_listings on combined branches."""
from xml.etree import ElementTree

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
            data = self.request("/download", 200, dict(token=self.token("/order")))
            self.assertIn(text, "".join(ElementTree.fromstring(data).itertext()))
        self.assertEqual(self.shop.growth.report(self.shop.store)["simulated_minor_units"], {"USD": 3400})
