"""One-shot local acquisition rehearsal and research intake. No outbound transports."""
import json
import re
from datetime import date
from xml.etree import ElementTree as ET

from core import Store
from growth.adapter import growth, sample
from growth.discovery import GUIDES
from growth.listings import Listings


def opportunities(records):
    """Validate operator-curated observations separately from commercial estimates."""
    output = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {"id", "observed", "estimate"}:
            raise ValueError("Invalid record")
        key = record["id"]
        if not isinstance(key, str) or not re.fullmatch("[a-z0-9-]{1,64}", key) or key in output:
            raise ValueError("Invalid or duplicate research ID")
        observation = record["observed"]
        estimate = record["estimate"]
        if (not isinstance(observation, dict) or set(observation) !=
                {"source", "discovered", "segment", "problem", "evidence", "competition"}
                or not isinstance(estimate, dict) or set(estimate) !=
                {"offer", "complexity", "price_minor", "currency", "difficulty", "risks", "next_action"}):
            raise ValueError("Missing research fields")
        for value in [*observation.values(), *(v for k, v in estimate.items() if k != "price_minor")]:
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 500 or not value.isprintable():
                raise ValueError("Invalid research text")
        if (date.fromisoformat(observation["discovered"]) > date.today()
                or type(estimate["price_minor"]) is not int or estimate["price_minor"] < 1
                or not re.fullmatch("[A-Z]{3}", estimate["currency"])
                or any(estimate[k] not in ("low", "medium", "high") for k in ("complexity", "difficulty"))):
            raise ValueError("Invalid estimate or date")
        output[key] = dict(id=key, observed=observation.copy(), estimate=estimate.copy(),
                           status="owner review", mode="demo")
    return list(output.values())


def sitemap(paths):
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in sorted(set(paths)):
        if not re.fullmatch("/[a-z0-9/-]*", path) or path.startswith("//"):
            raise ValueError("Invalid path")
        ET.SubElement(ET.SubElement(root, "url"), "loc").text = "http://127.0.0.1:8090" + path
    return ET.tostring(root, encoding="unicode")


def rehearsal():
    store = Store(":memory:", growth=growth)
    try:
        tracker = sample()
        tracker.transition("m1", "approved")
        draft = tracker.preview("m1")
        tracker.record("demo-view", "view", "product", "p1", "campaign", "m1")
        oid = tracker.checkout(store, "product", "p1", "campaign", "m1")
        store.work()
        store.download(oid, store.approve(oid))
        tracker.transition("m1", "draft")
        return dict(draft=draft, activity=tracker.history, events=tracker.events,
                    report=tracker.report(store))
    finally:
        store.db.close()


def inbound():
    """One local draft per reviewed guide, with no traffic or orders generated."""
    listings = Listings()
    tracker = listings.tracker
    drafts = []
    try:
        for path, (title, summary, key, label, _) in GUIDES.items():
            kind, row = listings.rows[key]
            cid = "guide-" + key
            tracker.draft(dict(id=cid, kind=kind, offer_id=key, status="draft"))
            tracker.transition(cid, "approved")
            try:
                preview = tracker.preview(cid)
                drafts.append(dict(preview, title=title, summary=summary, path=path,
                                   recommendation=label, proposed_minor=row["amount"],
                                   currency=row["currency"], review="owner required"))
            finally:
                tracker.transition(cid, "draft")
        return dict(mode="demo", drafts=drafts, history=tracker.history,
                    report=tracker.report(listings.store))
    finally:
        listings.store.db.close()


def discovery_paths():
    from growth.positioning import PITCH
    return ["/", "/products", "/services", "/product", "/service", "/tools", "/tools/price", "/faq",
            "/learn", *GUIDES, *("/offers/" + key for key in PITCH)]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("demo", "sitemap", "research", "inbound"))
    args = parser.parse_args()
    if args.action == "sitemap":
        print(sitemap(discovery_paths()))
    elif args.action == "inbound":
        print(json.dumps(inbound(), indent=2))
    elif args.action == "demo":
        print(json.dumps(rehearsal(), indent=2))
    else:
        import sys
        try:
            data = sys.stdin.read(65537)
            if len(data) > 65536:
                raise ValueError
            print(json.dumps(opportunities(json.loads(data)), indent=2))
        except (TypeError, ValueError, RecursionError):
            raise SystemExit("Invalid research batch. Check the synthetic example.") from None
