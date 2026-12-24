"""Build synthetic samples only with python -m production.review NEW_DIRECTORY."""
import argparse
from pathlib import Path

from core import SAMPLES
from . import INDEX
from .demo import EXAMPLES
from .exports import package


def samples():
    for (kind, offer), row in INDEX.items():
        order = dict(SAMPLES["order"], status="paid", kind=kind, id="DEMO",
                     offer_id=offer, amount=row["amount"], currency=row["currency"])
        job = dict(SAMPLES["production_job"], order_id="DEMO", id=offer)
        if kind == "product":
            yield offer, job, order, {}
            continue
        fields = EXAMPLES[offer]
        variants = {offer: fields}
        if offer == "billing-v1":
            variants = {"quotation": fields, "invoice": dict(fields, type="Invoice", reference="I-017")}
        for name, values in variants.items():
            yield name, dict(job, id=name), order, {("DEMO", order["customer_id"], offer): values}


def build(folder):
    # Complete every check before writing any review packages.
    packages = {name: package(job, order, bindings) for name, job, order, bindings in samples()}
    folder.mkdir(mode=0o700)
    for name, data in packages.items():
        (folder / (name + ".zip")).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
