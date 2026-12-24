"""Trusted, single-process sandbox adapter. No network or shared DB writes."""
import re
from collections import Counter
from datetime import UTC, datetime
from unicodedata import category

from jsonschema import ValidationError

from core import SAMPLES, SCHEMAS, uid


def check(name, record):
    try:
        SCHEMAS[name].validate(record)
    except ValidationError as exc:
        raise ValueError("Invalid v1 record") from exc
    if not re.fullmatch(r"[!-~]+", record["id"]):
        raise ValueError("Expected printable ASCII identifier")
    for value in record.values():
        if isinstance(value, str) and (value != value.strip() or
                                       any(category(c).startswith("C") for c in value)):
            raise ValueError("Invalid text")


class Growth:
    def __init__(self):
        self._offers = {}
        self._campaigns = {}
        self._events = {}
        self._orders = {}
        self.history = []

    def add(self, kind, offer):
        if kind not in ("product", "service"):
            raise ValueError("Unknown kind")
        check(kind, offer)
        key = kind, offer["id"]
        if key in self._offers or type(offer["amount"]) is not int or offer["amount"] >= 2**63:
            raise ValueError("Duplicate offer or unsupported amount")
        self._offers[key] = offer.copy()

    def offer(self, kind, offer_id):
        if not isinstance(kind, str) or not isinstance(offer_id, str):
            raise ValueError("Invalid reference")
        try:
            return self._offers[kind, offer_id].copy()
        except KeyError:
            raise ValueError("Missing offer") from None

    def draft(self, record):
        check("marketing_campaign", record)
        self.offer(record["kind"], record["offer_id"])
        if record["status"] != "draft" or record["id"] in self._campaigns:
            raise ValueError("Expected new draft")
        self._campaigns[record["id"]] = record.copy()
        self.history.append(record.copy())

    def transition(self, cid, status):
        """Local operator only. Returning to draft stops attributed activity."""
        if not isinstance(cid, str) or cid not in self._campaigns:
            raise ValueError("Missing campaign")
        current = self._campaigns[cid]
        updated = dict(current, status=status)
        check("marketing_campaign", updated)
        if current == updated:
            raise ValueError("Already in requested state")
        self._campaigns[cid] = updated
        self.history.append(updated.copy())
        return updated.copy()

    @property
    def events(self):
        return [event.copy() for event in self._events.values()]

    def record(self, event_id, action, kind, offer_id, source="direct", campaign=None):
        self.offer(kind, offer_id)
        if (action not in ("visit", "view", "enquiry", "checkout", "feedback", "preview")
                or source not in ("direct", "calculator", "campaign", "referral", "guide")
                or not isinstance(event_id, str) or not 1 <= len(event_id) <= 128
                or not event_id.isprintable() or not event_id.strip()
                or (source == "campaign") != (campaign is not None)):
            raise ValueError("Invalid event")
        if campaign is not None:
            if not isinstance(campaign, str) or self._campaigns.get(campaign) != dict(
                    id=campaign, kind=kind, offer_id=offer_id, status="approved"):
                raise ValueError("Inactive or unrelated campaign")
        event = dict(id=event_id, mode="demo", action=action, kind=kind,
                     offer_id=offer_id, source=source, campaign=campaign)
        previous = self._events.get(event_id)
        if previous:
            if previous != dict(event, recorded=previous["recorded"]):
                raise ValueError("Conflicting event")
            return False
        self._events[event_id] = dict(event, recorded=datetime.now(UTC).isoformat())
        return True

    def preview(self, cid):
        """At most one acquisition draft per approved campaign per run."""
        if not isinstance(cid, str) or cid not in self._campaigns:
            raise ValueError("Missing campaign")
        row = self._campaigns[cid]
        kind, oid = row["kind"], row["offer_id"]
        if self.record(cid, "preview", kind, oid, "campaign", cid):
            return {"mode": "demo", "headline": "Explore " + self.offer(kind, oid)["title"],
                    "kind": kind, "offer_id": oid, "sent": False}

    def checkout(self, store, kind, offer_id, source="direct", campaign=None, *, fields=None, customer=None):
        from core import simulate
        from secrets import token_bytes

        if self.offer(kind, offer_id) != store.offers.get((kind, offer_id)):
            raise ValueError("Unsupported checkout")
        attempt = uid()
        self.record(attempt, "checkout", kind, offer_id, source, campaign)
        oid = simulate(store, token_bytes(32), kind, offer_id, fields, customer)
        self._orders[oid] = attempt
        return oid

    def report(self, store):
        totals = Counter(e["action"] for e in self._events.values())
        sources = Counter(e["source"] for e in self._events.values())
        amounts = Counter()
        groups = {}
        for event in self._events.values():
            key = event["kind"], event["offer_id"], event["campaign"]
            groups.setdefault(key, Counter())[event["action"]] += 1
        outcomes = Counter()
        paid_by_source = Counter()
        paid = 0
        for row in store.dashboard():
            if row["id"] in self._orders and row["verified_minor_units"] is not None:
                event = self._events[self._orders[row["id"]]]
                groups[event["kind"], event["offer_id"], event["campaign"]]["paid"] += 1
                amounts[row["currency"]] += row["verified_minor_units"]
                outcomes[row["status"]] += 1
                paid_by_source[event["source"]] += 1
                paid += 1
        return dict(mode="demo", actions=dict(totals), events_by_source=dict(sources),
                    paid_by_source=dict(paid_by_source), paid_order_states=dict(outcomes),
                    attempts_without_receipt=totals["checkout"] - paid,
                    simulated_minor_units=dict(amounts), paid=paid,
                    checkout_to_paid=paid / totals["checkout"] if totals["checkout"] else None,
                    breakdown=[dict(kind=k, offer_id=o, campaign=c, counts=dict(v))
                               for (k, o, c), v in groups.items()])


def sample(samples=SAMPLES):
    growth = Growth()
    for kind in ("product", "service"):
        growth.add(kind, samples[kind])
    growth.draft(samples["marketing_campaign"])
    return growth


def growth(samples):
    """Core Store growth callback. Return detached validated lists."""
    catalogue = sample(samples)
    if samples["product"]["id"] != "p1":
        raise ValueError("Legacy demo requires p1")
    return {kind: [catalogue.offer(kind, samples[kind]["id"])]
            for kind in ("product", "service")} | {"marketing_campaign": catalogue.history}
