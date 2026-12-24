"""Trusted in-process sandbox adapters. No outbound requests."""
import hashlib
import hmac
import json
import time


def catalog(samples):
    return {name: [samples[name]] for name in ("product", "service", "marketing_campaign")}


def validate_catalog(records, schemas):
    offers = {}
    for kind in ("product", "service"):
        for item in records[kind]:
            schemas[kind].validate(item)
            key = kind, item["id"]
            if key in offers or type(item["amount"]) is not int:
                raise ValueError("Ambiguous offer")
            offers[key] = item.copy()
    for campaign in records["marketing_campaign"]:
        schemas["marketing_campaign"].validate(campaign)
        if (campaign["kind"], campaign["offer_id"]) not in offers:
            raise ValueError("Unknown campaign offer")
    return offers


def produce(job, order):
    label = "guide" if order["kind"] == "product" else "review"
    content = f"AutoForge sample {label}\nOrder {order['id']}\n".encode()
    return dict(id=job["id"], production_job_id=job["id"], quality="passed"), content


def validate_output(result, job, order, schema):
    record, data = result
    schema.validate(record)
    if record["production_job_id"] != job["id"] or record["quality"] != "passed":
        raise ValueError("Invalid production result")
    if type(data) is not bytes or not 0 < len(data) <= 65536:
        raise ValueError("Invalid artifact")
    if order["id"] not in data.decode("utf-8").split():
        raise ValueError("Missing order reference")
    return record, data


def stripe_test(raw, header, secret):
    """Verify Stripe test endpoint signature before normalizing a PaymentIntent."""
    parts = [part.strip().partition("=") for part in header.split(",")]
    stamps = [v for k, _, v in parts if k == "t"]
    if len(stamps) != 1 or not stamps[0].isdigit():
        raise PermissionError()
    stamp = stamps[0]
    if abs(time.time() - int(stamp)) > 300:
        raise PermissionError()
    expected = hmac.new(secret.encode(), stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, v) for k, _, v in parts if k == "v1"):
        raise PermissionError()
    event = json.loads(raw)
    obj = event["data"]["object"]
    if (event["livemode"] is not False or obj["livemode"] is not False
            or event["type"] != "payment_intent.succeeded"
            or obj["object"] != "payment_intent" or obj["status"] != "succeeded"
            or not obj["id"].startswith("pi_") or type(obj["amount_received"]) is not int):
        raise ValueError("Expected successful test PaymentIntent")
    return dict(id=obj["id"], order_id=obj["metadata"]["order_id"],
                amount=obj["amount_received"], currency=obj["currency"].upper(), status="verified")
