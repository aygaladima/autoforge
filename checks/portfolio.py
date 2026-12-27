"""Disposable commercial worker qualification. Run inside a networkless worker."""
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import platform
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

import access
import artifacts
from checks.rehearse import checkout, check
from core import legacy_format
from growth.desk import USD
from integration import application
from production.demo import EXAMPLES
from production.portfolio import PRODUCTS, verify
from production.render import render


def cases():
    for sku in USD:
        if sku in PRODUCTS:
            yield sku, None, "zip"
            continue
        variants = [EXAMPLES.get(sku)]
        if sku == "billing-v1":
            variants.append(dict(variants[0], type="Invoice", reference="I-017"))
        for fields in variants:
            ext = legacy_format(sku)
            for fmt in (ext, "xlsx" if ext == "fods" else "docx", "pdf", "zip"):
                yield sku, fields, fmt


def exercise(path):
    store = application(path)
    metrics = []
    with closing(store.db) as db:
        buyer = access.enroll(db, "review", "customer", secrets.token_urlsafe(24))
        for sku in USD:
            for prefix in ("offer.", "auto."):
                access.control(db, dict(id="fixture", role="owner"), prefix+sku, True)
        repeat = [(key, None, "zip") for key in PRODUCTS]
        for n, (sku, fields, fmt) in enumerate([*cases(), *repeat], 1):
            order = store.create({"id": buyer}, "service" if fields else "product", sku,
                                 fields, output=None if fmt == legacy_format(sku) else fmt)
            check((order["currency"], order["amount"]) == ("USD", USD[sku]), sku)
            checkout(store, buyer, order, n)
        check(n == 30, "Unexpected catalogue")
    # The worker reopens the paid queue with only a database path.
    worker = application(path)
    with closing(worker.db) as db:
        pending = list(db.execute("SELECT * FROM orders ORDER BY rowid"))
        for row, (sku, fields, fmt) in zip(pending, [*cases(), *repeat], strict=True):
            oid = row["id"]
            check(row["offer_id"] == sku, "Unexpected order")
            start = time.monotonic()
            check(worker.tick(), "Missing worker job")
            data = worker.download(oid, "", buyer, automatic=True)
            ms = round(1000*(time.monotonic()-start))
            artifacts.validate(fmt, data)
            if sku in PRODUCTS:
                verify(sku, data)
            elif fmt == "zip":
                with ZipFile(BytesIO(data)) as archive:
                    original, = [name for name in archive.namelist() if name.endswith((".fods", ".fodt"))]
                    check(archive.read(original) == render(oid, sku, fields or {}), "Wrong original")
            elif fmt in ("fods", "fodt"):
                check(data == render(oid, sku, fields or {}), "Wrong delivery")
            metrics.append([sku, fmt, ms, len(data)])
        check(not worker.tick(), "Unexpected duplicate work")
    # A reopened ledger can recover stored files without regenerating them.
    recovered = application(path)
    with closing(recovered.db) as db:
        for row in pending:
            oid = row["id"]
            recovered.recover(oid)
            data = recovered.download(oid, recovered.approve(oid), buyer)
            ext, sha = db.execute("SELECT ext,sha FROM artifacts WHERE oid=?", (oid,)).fetchone()
            check(artifacts.validate(ext, data) == sha, "Recovery mismatch")
        check(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Ledger corruption")
    return dict(orders=len(metrics), db_bytes=path.stat().st_size,
                cold_zip_ms=sum(r[2] for r in metrics[-10:-5]),
                warm_zip_ms=sum(r[2] for r in metrics[-5:]), results=metrics)


def limits():
    root = Path("/sys/fs/cgroup")
    def read(name):
        return (root/name).read_text().strip()
    return dict(cpu=read("cpu.max"), memory=read("memory.max"), processes=read("pids.max"),
                peak=read("memory.peak"), tmp_bytes=shutil.disk_usage("/tmp").total)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        info = limits()
        if "--compact" in sys.argv:
            quota, period = info["cpu"].split()
            check(quota != "max" and 5*int(quota) == 3*int(period)
                  and info["memory"] == str(2*2**30) and info["processes"] == "128"
                  and info["tmp_bytes"] == 256*2**20
                  and Path("/sys/fs/cgroup/memory.swap.max").read_text().strip() == "0",
                  "Required compact cgroup limits missing")
        if "--arm64" in sys.argv:
            check(platform.machine() == "aarch64", "Native ARM64 required")
            quota, period = info["cpu"].split()
            check(10*int(quota) == 11*int(period) and info["memory"] == str(3*2**30)
                  and info["processes"] == "128" and info["tmp_bytes"] == 256*2**20,
                  "Expected enforced A1 worker limits")
        print(platform.machine(), info, flush=True)
        result = exercise(Path(tmp)/"qualification.db")
        result.update(arch=platform.machine(), limits=limits(),
                      office=subprocess.check_output(["soffice", "--version"], text=True).strip())
        print(json.dumps(result, separators=(",", ":")), flush=True)
