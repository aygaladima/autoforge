"""Review a page-only Search Console Search Analytics response locally."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing

from growth.discovery import GUIDES
from growth.outreach import enabled
from growth.research import unique


def review(db, raw, origin, period):
    if not re.fullmatch(r"https://[a-z0-9.-]+", origin) or not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", period):
        raise ValueError
    if not 0 < len(raw) <= 1048576:
        raise ValueError
    export = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    if set(export) - {"rows", "responseAggregationType"} or not isinstance(export["rows"], list):
        raise ValueError
    pages = {origin + path: (path, guide) for path, guide in GUIDES.items()}
    seen = set()
    proposals = []
    for row in export["rows"]:
        if set(row) != {"keys", "clicks", "impressions", "ctr", "position"}:
            raise ValueError
        keys = row["keys"]
        if not isinstance(keys, list) or len(keys) != 1 or keys[0] not in pages or keys[0] in seen:
            raise ValueError
        seen.add(keys[0])
        path, (title, description, key, *_) = pages[keys[0]]
        clicks, impressions = row["clicks"], row["impressions"]
        if (any(type(v) is not int for v in (clicks, impressions))
                or not 0 <= clicks <= impressions or impressions == 0
                or any(type(row[k]) not in (float, int) or not math.isfinite(row[k]) for k in ("ctr", "position"))
                or not math.isclose(clicks / impressions, row["ctr"], abs_tol=1e-6)
                or row["position"] < 1):
            raise ValueError
        proposals.append(dict(path=path, offer=key, title=title, description=description,
                              clicks=clicks, impressions=impressions))
    drafts = []
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS search_reviews(
            origin TEXT, period TEXT, path TEXT, PRIMARY KEY(origin,period,path))""")
        for item in sorted(proposals, key=lambda p: -p["impressions"]):
            key = item["offer"]
            result = "paused"
            if enabled(db, "global") and enabled(db, key):
                inserted = db.execute("INSERT OR IGNORE INTO search_reviews VALUES(?,?,?)",
                                      (origin, period, item["path"])).rowcount
                result = "review" if inserted else "duplicate"
                if inserted:
                    drafts.append(item)
            db.execute("INSERT INTO log(action,subject,result) VALUES('search-review',?,?)",
                       (period + " " + key, result))
    return dict(source="operator-supplied, unverified", period=period, published=False, reviews=drafts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("origin")
    parser.add_argument("month")
    args = parser.parse_args()
    try:
        path = Path(os.environ["GROWTH_REGISTER"]).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
            print(json.dumps(review(db, sys.stdin.buffer.read(1048577), args.origin, args.month), indent=2))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError, OSError, sqlite3.Error):
        raise SystemExit("Check register and minimized monthly page export. No publication.") from None
