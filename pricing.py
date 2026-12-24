"""Optional owner-provisioned prices in whole kobo. No exchange rates."""
import json
import os
from pathlib import Path


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate price")
    return result


def prices():
    path = os.getenv("NGN_PRICES_FILE")
    if not path:
        return {}
    from production import INDEX
    data = json.loads(Path(path).read_text(), object_pairs_hook=unique)
    if (not isinstance(data, dict) or not data or not data.keys() <= {k for _, k in INDEX}
            or any(type(v) is not int or not 0 < v < 2**53 for v in data.values())):
        raise ValueError("Expected offer IDs and positive integer kobo amounts")
    return data


def matches(offer, order):
    if order["currency"] == "NGN":
        return prices().get(offer["id"]) == order["amount"]
    return (order["currency"], order["amount"]) == (offer["currency"], offer["amount"])
