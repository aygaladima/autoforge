import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from core import Store, SAMPLES, SCHEMAS, simulate
from production import INDEX, catalog, make_production, production, render
from production.demo import EXAMPLES, demo
from production.requirements import validate

KEY = b"t" * 32
JOB = dict(SAMPLES["production_job"], order_id="DEMO")
ORDER = dict(SAMPLES["order"], status="paid", id="DEMO")
PREVIEWS = Path(__file__).parent / "production" / "previews"


def service(offer, data):
    order = dict(ORDER, kind="service", offer_id=offer, amount=INDEX["service", offer]["amount"])
    return make_production({("DEMO", "c1", offer): data}), order


class Production(unittest.TestCase):
    def test_v1_and_replay(self):
        for kind, offer in [("product", "p1"), ("service", "s1"), *INDEX]:
            with self.subTest(offer=offer):
                if offer in EXAMPLES:
                    produce, order = service(offer, EXAMPLES[offer])
                else:
                    item = INDEX.get((kind, offer), SAMPLES[kind])
                    produce = production
                    order = dict(ORDER, kind=kind, offer_id=offer, amount=item["amount"])
                result = produce(JOB, order)
                SCHEMAS["deliverable"].validate(result[0])
                self.assertEqual(result[0]["production_job_id"], JOB["id"])
                self.assertEqual(result[0]["quality"], "passed")
                self.assertEqual(result, produce(dict(JOB, attempts=2, status="running"), order))
                self.assertIn(b"DEMO", result[1].split())
                self.assertNotIn(b"customer_id", result[1])
                self.assertLessEqual(len(result[1]), 65536)

    def test_bad_inputs(self):
        for change in [dict(order_id="other"), dict(status="complete"), dict(extra=1),
                       dict(attempts=-1), dict(attempts=1.0), dict(id="")]:
            with self.assertRaises(ValueError):
                production(dict(JOB, **change), ORDER)
        for change in [dict(status="pending"), dict(amount=1), dict(currency="NGN"),
                       dict(offer_id="unknown"), dict(kind="service"), dict(extra=1)]:
            with self.assertRaises(ValueError):
                production(JOB, dict(ORDER, **change))
        with self.assertRaises(ValueError):
            production(dict(JOB, order_id="../x"), dict(ORDER, id="../x"))

    def test_requirements(self):
        for offer, fields in EXAMPLES.items():
            for change in [dict(business=x) for x in ("=1+1", "../x", "a\n", "<script>", "a"*200)] + [
                    dict(upload="a.zip"), dict(business=None)]:
                with self.assertRaises(ValueError):
                    validate(offer, dict(fields, **change))
        for change in [dict(quantity=True), dict(quantity=1.0), dict(unit_minor=-1),
                       dict(until="2027-02-29"), dict(until="2026-12-31"), dict(currency="XYZ")]:
            with self.assertRaises(ValueError):
                validate("billing-v1", dict(EXAMPLES["billing-v1"], **change))
        for items in [[], ["Same"]*6, ["=A1", "a", "b", "c", "d", "e"]]:
            with self.assertRaises(ValueError):
                validate("planner-v1", dict(EXAMPLES["planner-v1"], items=items))

    def test_binding_and_isolation(self):
        fields = dict(EXAMPLES["brief-v1"], business="A & B")
        produce, order = service("brief-v1", fields)
        fields["business"] = "Changed"
        self.assertIn(b"A &amp; B", produce(JOB, order)[1])
        with self.assertRaises(ValueError):
            produce(JOB, dict(order, customer_id="other"))
        with self.assertRaises(ValueError):
            produce(dict(JOB, order_id="other"), dict(order, id="other"))
        with self.assertRaises(ValueError):
            production(JOB, order)

    def test_workbook_formulas_and_values(self):
        rows = ET.fromstring(render.MASTER).findall(".//{*}table-row")
        total = 0
        for i, row in enumerate(rows[5:11], 6):
            cells = row.findall("{*}table-cell")
            units, cost, price, gross, margin = [float(c.get(
                "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value")) for c in cells[1:6]]
            self.assertAlmostEqual(units*(price-cost), gross)
            self.assertAlmostEqual((price-cost)/price, margin)
            self.assertIn(f"of:=[.B{i}]*([.D{i}]-[.C{i}])", cells[4].attrib.values())
            self.assertIn(f'of:=IF([.D{i}]=0;"";([.D{i}]-[.C{i}])/[.D{i}])', cells[5].attrib.values())
            total += gross
        self.assertEqual(total, 366)
        self.assertIn(b'of:=SUM([.E6:.E11])" office:value-type="float" office:value="366"', render.MASTER)
        with patch.object(render, "MASTER", render.MASTER.replace(b"366", b"999")):
            with self.assertRaises(ValueError):
                render.spreadsheet("DEMO", {})

    def test_previews(self):
        for name, offer in [("planner-v1.fods", "planner-v1"), ("brief-v1.fodt", "brief-v1"),
                            ("Quotation.fodt", "billing-v1"), ("Invoice.fodt", "billing-v1")]:
            fields = EXAMPLES[offer]
            if name == "Invoice.fodt":
                fields = dict(fields, type="Invoice", reference="I-017")
            produce, order = service(offer, fields)
            data = produce(JOB, order)[1]
            self.assertEqual(data, (PREVIEWS / name).read_bytes())
            if offer == "billing-v1":
                self.assertIn(b"USD 153.00", data)
        self.assertEqual(render.money("NGN", 100005), "NGN 1,000.05")

    def test_all_downloads(self):
        for kind, offer in INDEX:
            ET.fromstring(demo(kind, offer, EXAMPLES.get(offer)))

    def test_corruption_restart_review_and_recovery(self):
        with tempfile.TemporaryDirectory() as path:
            db = path + "/state.db"
            store = Store(db, catalog, production)
            oid = simulate(store, KEY, "product", "pricing-v1")
            bad = render.spreadsheet(oid, {}).replace(b"SUM(", b"MAX(")
            with patch.object(render, "render", return_value=bad):
                self.assertTrue(store.work())
                store.db.close()
                store = Store(db, catalog, production)
                self.addCleanup(store.db.close)
                self.assertTrue(store.work())
                self.assertTrue(store.work())
            self.assertEqual(store.dashboard()[0]["status"], "exception")
            self.assertEqual(store.db.execute("SELECT action FROM audit ORDER BY rowid DESC").fetchone()[0],
                             "review_required")
            self.assertEqual(store.db.execute("SELECT count(*) FROM files").fetchone()[0], 0)
            with self.assertRaises(ValueError):
                store.approve(oid)
            store.requeue(oid)
            self.assertTrue(store.work())
            self.assertFalse(store.work())
            token = store.approve(oid)
            self.assertEqual(store.download(oid, token), render.spreadsheet(oid, {}))
            with self.assertRaises(PermissionError):
                store.download(oid, token)
            self.assertEqual(store.db.execute("SELECT count(*) FROM files").fetchone()[0], 1)
