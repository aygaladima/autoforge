"""Offline screening for an authorized Open Contracting release package."""
import json
import re
from datetime import UTC, datetime

from production.portfolio import INDEX

# Map specific phrases to possible template fits. Never treat a hit as a sale.
TERMS = {
    "cash13-v1": ("cash forecast template", "13-week cash forecast"),
    "reorder-v1": ("reorder spreadsheet", "stock planning workbook"),
    "followup-v1": ("invoice tracker", "quotation tracker"),
    "collections-v1": ("collections and cash workbook",),
    "operations-v1": ("stock and cash planning templates",),
    "pricing-v1": ("pricing spreadsheet", "gross margin", "price calculator"),
    "planner-v1": ("custom pricing workbook", "custom cost spreadsheet"),
    "brief-v1": ("project brief template", "project scoping document"),
    "billing-v1": ("invoice template", "quotation template"),
}


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def latest_releases(raw, source):
    if source not in ("synthetic", "contracts-finder") or not 0 < len(raw) <= 1_048_576:
        raise ValueError("Expected one bounded release package")
    package = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    releases = package["releases"]
    if not isinstance(releases, list) or len(releases) > 500:
        raise ValueError("Too many releases")
    latest = {}
    for release in releases:
        ocid = release["ocid"]
        if not re.fullmatch(r"ocds-[a-z0-9]{6}-[A-Za-z0-9_-]{1,100}", ocid):
            raise ValueError("Invalid OCID")
        stamp = datetime.fromisoformat(release["date"])
        if stamp.tzinfo is None:
            raise ValueError("Missing timezone")
        if ocid in latest and stamp == latest[ocid][0] and release != latest[ocid][1]:
            raise ValueError("Ambiguous release timestamp")
        if ocid not in latest or stamp > latest[ocid][0]:
            latest[ocid] = stamp, release

    return latest


def screen(raw, source="synthetic"):
    return matches(latest_releases(raw, source), source)


def matches(latest, source):
    results = []
    for ocid, (stamp, release) in sorted(latest.items()):
        tender = release.get("tender", {})
        if tender.get("status") != "active":
            continue
        text = " ".join(tender.get(k, "") for k in ("title", "description")).casefold()
        for key, terms in TERMS.items():
            hits = [term for term in terms if re.search(r"\b" + term + r"\b", text)]
            if not hits:
                continue
            kind = "product" if ("product", key) in INDEX else "service"
            offer = INDEX[kind, key]
            results.append(dict(
                id=f"{ocid}-{key}", source=source, mode="demo" if source == "synthetic" else "unverified import",
                discovered=datetime.now(UTC).date().isoformat(),
                observed=dict(ocid=ocid, released=stamp.isoformat(), matching_phrases=hits,
                              segment="public procurement", competition="unknown"),
                estimate=dict(offer=key, proposed_minor=offer["amount"], currency=offer["currency"],
                              problem="Possible need for " + offer["title"], complexity="unknown",
                              acquisition_difficulty="unknown", risk="Keyword match may be unrelated or expired"),
                next_action="Check current notice, eligibility, scope, rights and competition before owner review"))
    return results


if __name__ == "__main__":
    import argparse
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=("synthetic", "contracts-finder"), default="synthetic")
    try:
        print(json.dumps(screen(sys.stdin.buffer.read(1_048_577), parser.parse_args().source), indent=2))
    except (AttributeError, ValueError, KeyError, TypeError, RecursionError):
        raise SystemExit("Invalid release package. Check source fields and size.") from None
