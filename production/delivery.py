"""Opt-in bundle review for a separate synthetic database. No live migration."""
from io import BytesIO
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from artifacts import MIME
from . import INDEX, make_production

MARKER = "production-bundle-review-v1"
BUDGET = 90  # Reserve 30 seconds of Core's lease for validation and commit.


def initialize(path):
    """Select the delivery mode once, before any process accepts orders."""
    from integration import application
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    store = application(path)
    try:
        with store.db:
            store.db.execute("INSERT INTO migrations VALUES(?)", (MARKER,))
    finally:
        store.db.close()


def enabled(db):
    return bool(db.execute("SELECT 1 FROM migrations WHERE name=?", (MARKER,)).fetchone())


def isolated_package(job, order, fields):
    """Use a separate process group and a private temporary tree for each attempt."""
    request = json.dumps([job, order, fields], allow_nan=False).encode()
    with tempfile.TemporaryDirectory() as private:
        env = dict(PATH=os.environ["PATH"], HOME=private, TMPDIR=private,
                   LC_ALL="C.UTF-8", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
        with subprocess.Popen(
            [sys.executable, "-m", "production.convert_job"], env=env,
            cwd=Path(__file__).resolve().parents[1], start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                data, _ = proc.communicate(request, timeout=BUDGET)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                raise ValueError("Export budget exceeded") from None
            if proc.returncode:
                raise ValueError("Conversion or quality check failed")
            return data


def producer(db, bindings):
    """Keep legacy fixtures and all existing databases on their original callback."""
    flat = make_production(bindings)
    if not enabled(db):
        return flat

    def deliver(job, order):
        record, original = flat(job, order)
        offer = order["offer_id"]
        if (order["kind"], offer) not in INDEX:
            return record, original
        fields = bindings.get((order["id"], order["customer_id"], offer))
        data = isolated_package(job, order, fields)
        sheet = offer in ("pricing-v1", "planner-v1")
        name = "Planner.fods" if sheet else "Document.fodt"
        office = "Planner.xlsx" if sheet else "Document.docx"
        pdf = "Planner.pdf" if sheet else "Document.pdf"
        with ZipFile(BytesIO(data)) as archive:
            if (archive.namelist() != [name, office, pdf, "Start here.txt"]
                    or archive.read(name) != original):
                raise ValueError("Export did not match the approved order")
        return record, data, dict(version=1, order_id=order["id"],
                                  customer_id=order["customer_id"], format="zip", mime=MIME["zip"])
    return deliver


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_database")
    initialize(parser.parse_args().new_database)
