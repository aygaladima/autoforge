"""Module-local service payloads. Never add fields to a v1 order."""
from datetime import date
import json

from jsonschema import Draft202012Validator, FormatChecker


def label(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit,
            "pattern": r"^[A-Za-z0-9][A-Za-z0-9 &.,'()/#%+-]*$",
            "not": {"pattern": r"[\r\n]|  | $"}}


def schema(**fields):
    return {"type": "object", "properties": fields, "additionalProperties": False,
            "required": [k for k in fields if k != "note"]}


currency = {"enum": ["USD", "GBP", "EUR", "NGN"]}
day = {"type": "string", "format": "date", "maxLength": 10}
header = dict(business=label(40), client=label(40), reference=label(20), note=label(120))
SCHEMAS = {
    "planner-v1": schema(business=label(32), currency=currency,
                         items={"type": "array", "minItems": 6, "maxItems": 6,
                                "uniqueItems": True, "items": label(14)}),
    "brief-v1": schema(**header, title=label(60), objective=label(180), scope=label(240),
                       acceptance=label(180), deadline=day),
    "billing-v1": schema(**header, type={"enum": ["Quotation", "Invoice"]},
                         issued=day, until=day, description=label(100), currency=currency,
                         quantity={"type": "integer", "minimum": 1, "maximum": 9999},
                         unit_minor={"type": "integer", "minimum": 1, "maximum": 99999999}),
}
VALIDATORS = {k: Draft202012Validator(v, format_checker=FormatChecker())
              for k, v in SCHEMAS.items()}


def validate(offer, data):
    if offer not in VALIDATORS or not VALIDATORS[offer].is_valid(data):
        raise ValueError("Invalid service requirements")
    if offer == "billing-v1":
        if (type(data["quantity"]) is not int or type(data["unit_minor"]) is not int
                or date.fromisoformat(data["until"]) < date.fromisoformat(data["issued"])):
            raise ValueError("Check billing dates and integer amounts")


def _unique_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field")
    return fields


def decode_requirements(offer, raw):
    """Decode one bounded service request before binding it to a trusted order."""
    if type(raw) is not bytes or not 0 < len(raw) <= 4096:
        raise ValueError("Expected 1 to 4096 bytes")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        validate(offer, data)
    except (ValueError, RecursionError):
        raise ValueError("Invalid service request") from None
    return data
