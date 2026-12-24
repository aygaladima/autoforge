"""Offline verification using the actual integrated order and claim paths."""
import hashlib
import json
import tempfile
from pathlib import Path
from integration import application
from production.demo import EXAMPLES
from core import SAMPLES
import artifacts

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder)/"test.db"
    api = application(path)
    worker = application(path)
    for key, fmt in [("pricing-v1","xlsx"), ("brief-v1","docx"),
                     ("billing-v1","pdf"), ("planner-v1","zip")]:
        order = api.create({"id":"test-customer"}, "service" if key in EXAMPLES else "product",
                           key, EXAMPLES.get(key), output=fmt)
        oid = order["id"]
        receipt = dict(SAMPLES["payment"],id=oid,order_id=oid,amount=order["amount"])
        assert api.record_verified(receipt)
        assert worker.tick() and api.dashboard()[0]["status"] == "ready", (key,api.dashboard()[0])
        assert not api.record_verified(receipt) and not worker.tick()
        data = api.download(oid, api.approve(oid), order["customer_id"])
        sha = artifacts.validate(fmt, data)
        api.recover(oid)
        assert api.download(oid, api.approve(oid)) == data
        print(key, fmt, len(data), sha, flush=True)
