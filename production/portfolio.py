"""Versioned ZIP-only products. Keep the original service snapshot revision intact."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import INDEX as FLAT_INDEX

ROOT = Path(__file__).with_name("workbooks")
PRODUCTS = json.loads((ROOT / "catalog.json").read_text())
INDEX = dict(FLAT_INDEX)
for sku, item in PRODUCTS.items():
    INDEX["product", sku] = dict(id=sku, title=item["title"], currency=item["currency"],
                                 amount=item["amount"])

MEMBERS = ("Working copy.xlsx", "Worked example.xlsx", "Preview.pdf", "Licence.txt", "Start here.txt")


def enabled(db, key):
    row = db.execute("SELECT value FROM controls WHERE name=?", ("offer."+key,)).fetchone()
    return row[0] == "1" if row else key not in PRODUCTS


def entries(key):
    components = PRODUCTS[key]["components"]
    for part in components or [key]:
        if PRODUCTS[part]["components"]:
            raise ValueError("Nested bundle")
        for name in MEMBERS:
            yield (part + "/" if components else "") + name, (ROOT / part / name).read_bytes()
    if components:
        yield "Start here.txt", (ROOT / key / "Start here.txt").read_bytes()


def verify(key, data):
    if hashlib.sha256(data).hexdigest() != PRODUCTS[key]["sha256"]:
        raise ValueError("Workbook package differs from approved version")


def validate_order(job, order, bindings):
    from core import SCHEMAS
    SCHEMAS["order"].validate(order)
    SCHEMAS["production_job"].validate(job)
    key = order["offer_id"]
    if (bindings or order["kind"] != "product" or order["status"] != "paid"
            or job["order_id"] != order["id"] or job["status"] != "running"
            or order["currency"] != "USD" or type(order["amount"]) is not int
            or order["amount"] != PRODUCTS[key]["amount"]):
        raise ValueError("Invalid workbook order")
    return key


def package(job, order, bindings):
    key = validate_order(job, order, bindings)
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, content in entries(key):
            # Retain the v1 DOS timestamp and member ordering for byte-identical retries.
            info = ZipInfo(name, (2026, 12, 25, 17, 40, 46))
            info.create_system = 3
            archive.writestr(info, content, compress_type=ZIP_DEFLATED)
    data = buf.getvalue()
    verify(key, data)
    return data
