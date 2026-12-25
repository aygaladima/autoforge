"""Reconcile minimized full tender snapshots in the local marketing register."""
import argparse
from contextlib import closing
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sqlite3
import sys

from growth.outreach import enabled
from growth.research import latest_releases, matches


def reconcile(db, raw, source):
    releases = latest_releases(raw, source)
    candidates = {key: [] for key in releases}
    for row in matches(releases, source):
        candidates[row["observed"]["ocid"]].append(row["estimate"]["offer"])
    updated = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS opportunity_state(
            source TEXT, ocid TEXT, stamp TEXT, offers TEXT, PRIMARY KEY(source,ocid))""")
        for key, (stamp, release) in releases.items():
            # Never interpret a missing status as a cancellation.
            if release.get("tender", {}).get("status") not in (
                    "planning", "planned", "active", "cancelled", "unsuccessful", "complete", "withdrawn"):
                raise ValueError("Full tender snapshot required")
            stamp = stamp.astimezone(UTC).isoformat(timespec="microseconds")
            offers = json.dumps(sorted(candidates[key]))
            previous = db.execute("SELECT stamp,offers FROM opportunity_state WHERE source=? AND ocid=?",
                                  (source, key)).fetchone()
            if previous and previous[0] == stamp and previous[1] != offers:
                raise ValueError("Conflicting snapshot")
            if not previous or previous[0] < stamp:
                db.execute("INSERT OR REPLACE INTO opportunity_state VALUES(?,?,?,?)",
                           (source, key, stamp, offers))
                updated += 1
        db.execute("INSERT INTO log(action,subject,result) VALUES('intake',?,?)", (source, str(updated)))
        review = []
        if enabled(db, "global"):
            for ocid, stamp, offers in db.execute("""SELECT ocid,stamp,offers FROM opportunity_state
                    WHERE source=? AND offers!='[]' ORDER BY stamp DESC,ocid""", (source,)):
                for offer in json.loads(offers):
                    if enabled(db, offer):
                        review.append(dict(ocid=ocid, released=stamp, offer=offer))
    return dict(source=source, updated=updated, unverified_review=review, contacted=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=("synthetic", "contracts-finder"), default="synthetic")
    args = parser.parse_args()
    try:
        path = Path(os.environ["GROWTH_REGISTER"]).resolve(strict=True)
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db:
            result = reconcile(db, sys.stdin.buffer.read(1048577), args.source)
            print(json.dumps(result, indent=2))
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError, OSError, sqlite3.Error):
        raise SystemExit("Check register and source snapshots. No contact made.") from None
