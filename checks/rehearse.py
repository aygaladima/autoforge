"""Offline owner acceptance on disposable data. No settings or account required."""
from contextlib import closing
from io import BytesIO
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time

import access
import artifacts
from growth.outreach import run
from growth.desk import USD
from growth.workflow import inbound
from integration import application
import operations
import payments
from production.demo import EXAMPLES
import readiness


def check(condition, stage):
    if not condition:
        raise RuntimeError(stage)


def audience(prices):
    drafts = inbound()["drafts"]
    check(drafts, "No guide drafts")
    with closing(sqlite3.connect(":memory:")) as db:
        def local(action, *args):
            result = run(db, action, *args)
            check(result["sent"] is False, "Unexpected dispatch")
            return result

        local("init")
        local("start")
        for i, draft in enumerate(drafts):
            offer = draft["offer_id"]
            person = f"demo-{i:04d}"
            check(draft["currency"] == "USD" and draft["proposed_minor"] == prices[offer]
                  and draft["sent"] is False, "Guide price or publication")
            local("approve", None, offer)
            check(local("draft", person, offer)["result"] == "blocked", "Consent required")
            local("request", person)
            local("confirm", person)
            check(local("draft", person, offer)["result"] == "owner review", "Draft missing")
            check(local("draft", person, offer)["result"] == "duplicate", "Duplicate draft")
            local("withdraw", person)
            check(not local("review")["drafts"], "Withdrawal failed")
            check(local("draft", person, offer)["result"] == "blocked", "Suppression failed")
        local("stop")
    return len(drafts)


def checkout(store, buyer, order, number):
    key = "sk_test_" + secrets.token_hex(24)
    oid = order["id"]
    receipt = dict(id=number, reference=oid, amount=order["amount"], currency="USD",
                   status="success", domain="test")

    def fixture(req, timeout):
        if req.get_method() == "POST":
            body = json.loads(req.data)
            check(all(body[k] == receipt[k] for k in ("reference","amount","currency")), "Price mismatch")
            data = dict(reference=oid, authorization_url="https://checkout.paystack.com/fixture")
        else:
            check(req.full_url.endswith("/verify/"+oid), "Verification reference")
            data = receipt
        response = BytesIO(json.dumps(dict(status=True, data=data)).encode())
        response.status = 200
        return response

    payments.initialize(store, oid, buyer, "buyer@example.invalid", key, transport=fixture)
    body = json.dumps(dict(event="charge.success", data=receipt)).encode()
    signature = hmac.digest(key.encode(), body, "sha512").hex()
    for expected in (True, False):
        check(payments.webhook(store, body, signature, key, transport=fixture) is expected, "Receipt replay")


def exercise(folder):
    path = Path(folder)/"private.db"
    store = application(path)
    prices = USD
    result = dict(synthetic=True, sends=0, guide_checks=audience(prices), deliveries={})
    with closing(store.db) as db:
        readiness.bind_profile(db, True)
        pwd = secrets.token_urlsafe(24)
        access.enroll(db, "buyer", "customer", pwd)
        actor = access.identify(db, "Bearer "+access.login(db,"buyer",pwd,customer_only=True))
        buyer = actor["id"]
        other = access.enroll(db, "other", "customer", secrets.token_urlsafe(24))
        formats = {"pricing-v1":"xlsx", "planner-v1":"zip", "brief-v1":"docx", "billing-v1":"pdf"}
        for i, offer in enumerate(prices, 1):
            fmt = formats.get(offer, "zip")
            access.control(db, dict(id="test",role="owner"), "offer."+offer, True)
            access.control(db, dict(id="test",role="owner"), "auto."+offer, True)
            order = store.create({"id":buyer}, "service" if offer in EXAMPLES else "product",
                                 offer, EXAMPLES.get(offer), output=fmt)
            oid = order["id"]
            check((order["amount"], order["currency"]) == (prices[offer], "USD"), "Catalogue")
            checkout(store, buyer, order, i)
            # A fresh process receives only the DB path. No requirements or receipt are resupplied.
            subprocess.run([sys.executable, "-c",
                            "from integration import application; import sys; application(sys.argv[1]).tick()",
                            str(path)], check=True, timeout=180)
            check(operations.releasable(store, oid, buyer), "Manual review required for "+offer)
            for customer in (other, buyer, buyer):
                try:
                    data = store.download(oid, "", customer, automatic=True)
                except PermissionError:
                    check(customer == other or offer in result["deliveries"], "Buyer denied")
                else:
                    check(customer == buyer and offer not in result["deliveries"], "Invalid download")
                    artifacts.validate(fmt, data)
                    result["deliveries"][offer] = fmt
        check(not list(readiness.payment_reviews(db)), "Unresolved payments")
        operations.ticket(store, actor, oid, "Download failure")
        with db:
            operations.housekeeping(db, int(time.time())+86401)
        check(store.operational_health()["urgent"] == 1, "Support escalation")
        result["support_escalated"] = True
        return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(exercise(folder), indent=2))
