"""Inject with Store(path, growth=catalog, production=production)."""
from copy import deepcopy
import json
from pathlib import Path
import re

import adapters
from core import SCHEMAS, SAMPLES
from . import render
from .requirements import validate

OFFERS = json.loads(Path(__file__).with_name("catalog.json").read_text())
INDEX = {(kind, item["id"]): item for kind, items in OFFERS.items() for item in items}
LEGACY = {(kind, SAMPLES[kind]["id"]): SAMPLES[kind] for kind in OFFERS}


def catalog(samples):
    records = adapters.catalog(samples)
    for kind, items in OFFERS.items():
        records[kind].extend(deepcopy(items))
    return records


def make_production(requirements):
    """Freeze trusted {(order_id, customer_id, offer_id): service fields} for retries."""
    snapshot = deepcopy(requirements)

    def produce(job, order):
        if not SCHEMAS["production_job"].is_valid(job) or not SCHEMAS["order"].is_valid(order):
            raise ValueError("Invalid v1 input")
        oid = order["id"]
        key = order["kind"], order["offer_id"]
        offer = INDEX.get(key) or LEGACY.get(key)
        if (not offer or job["order_id"] != oid or order["status"] != "paid"
                or job["status"] not in ("queued", "running")
                or type(job["attempts"]) is not int or type(order["amount"]) is not int
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", oid)
                or order["amount"] != offer["amount"] or order["currency"] != offer["currency"]):
            raise ValueError("Unsupported or inconsistent job")
        if key in LEGACY:
            result = adapters.produce(job, order)
            expected = "guide" if key[0] == "product" else "review"
            if result[1] != f"AutoForge sample {expected}\nOrder {oid}\n".encode():
                raise ValueError("Invalid sample")
        else:
            data = {}
            if key[0] == "service":
                data = snapshot.get((oid, order["customer_id"], key[1]))
                validate(key[1], data)
            content = render.render(oid, key[1], data)
            render.check(content, oid, key[1], data)
            result = dict(id=job["id"], production_job_id=job["id"], quality="passed"), content
        return adapters.validate_output(result, job, order, SCHEMAS["deliverable"])

    return produce


production = make_production({})
