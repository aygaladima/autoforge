"""Private operator snapshot. No transport, customer identities or provider calls."""
import argparse
from contextlib import closing
from html import escape
import json
import os
from pathlib import Path
import sqlite3

from growth.acquisition import score
from growth.desk import USD, check, digest
from growth.monitor import report, studio_traffic
from growth.outreach import enabled


def decide(db, ocid, offer, stamp, decision):
    """One current owner decision per imported notice, bound to its exact revision."""
    if decision not in ("qualified", "dismissed") or offer not in USD:
        raise ValueError
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not enabled(db, "global") or not enabled(db, offer):
            raise ValueError
        row = db.execute("""SELECT offers FROM opportunity_state
            WHERE source='contracts-finder' AND ocid=? AND stamp=?""", (ocid, stamp)).fetchone()
        if not row or offer not in json.loads(row[0]):
            raise ValueError
        db.execute("""CREATE TABLE IF NOT EXISTS opportunity_review(
            ocid TEXT PRIMARY KEY, stamp TEXT, offer TEXT, decision TEXT)""")
        db.execute("INSERT OR REPLACE INTO opportunity_review VALUES(?,?,?,?)",
                   (ocid, stamp, offer, decision))
        db.execute("INSERT INTO log(action,subject,result) VALUES('review-notice',?,?)",
                   (f"{ocid} {stamp} {offer}", decision))


def qualified(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='opportunity_review'").fetchone():
        return {}
    return dict(db.execute("""SELECT r.offer,count(*) FROM opportunity_review r
        JOIN opportunity_state s ON s.ocid=r.ocid AND s.stamp=r.stamp
        WHERE s.source='contracts-finder' AND r.decision='qualified' AND s.offers!='[]'
        GROUP BY r.offer"""))


def table(title, headers, rows):
    def cells(tag, values):
        return "<tr>" + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"
    return (f"<h2>{escape(title)}</h2><section><table>" + cells("th", headers)
            + "".join(cells("td", row) for row in rows) + "</table></section>")


def dashboard(db, store=None, cohort=None, visitors=None):
    check()
    counts = qualified(db)
    status = "Running locally" if enabled(db, "global") else "Paused"
    html = """<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width, initial-scale=1">
    <title>AutoForge acquisition</title><style>
    body{font:1rem/1.5 system-ui;color:#173443;margin:4% auto;width:92%;max-width:75rem}
    section{overflow:auto}table{border-collapse:collapse;width:100%}
    th,td{text-align:left;padding:.6rem;border-bottom:1px solid #ccdadd}
    th{background:#164d52;color:white}tr:nth-child(odd){background:#edf5f7}
    </style><h1>AutoForge acquisition</h1>"""
    html += f"<p>{status} · No sends or publication. Snapshot at generation time.</p>"
    html += table("Current imported notices · owner decisions",
                  ["Offer", "Campaign approved", "Qualified notices"],
                  [(k, "Yes" if enabled(db, k) else "No", counts.get(k, 0)) for k in USD])
    html += "<p>Owner assessment only. Recheck deadlines and eligibility. Excludes synthetic imports.</p>"
    if store is not None:
        traffic = studio_traffic(store)
        html += table("Private studio requests · includes repeats", ["Catalogue or sample PDF", "Requests"],
                      sorted(traffic.items()))
        demo, test = report(store), digest(store)
        views = {e["offer"]: e["count"] for e in demo["events"] if e["action"] == "view"}
        html += table("Private fixtures · excluded from sales", ["Offer", "Demo views", "Pending test orders",
                      "Verified test orders", "Delivered test orders"],
                      [(k, views.get(k, 0), t["pending"], t["verified_test_receipts"], t["delivered"])
                       for k, t in test["orders"].items()])
        html += f"<p>Exceptions requiring review · {sum(test['exceptions'].values())}</p>"
    if visitors is not None and (not cohort or visitors < cohort["cohort"]["qualified"]):
        raise ValueError
    if not cohort:
        return html + "<p>Commercial traffic, orders, conversion, revenue and satisfaction unavailable.</p></html>"
    html += "<p>Operator supplied · unverified cohort · distinct visitors " + (
        str(visitors) if visitors is not None else "unavailable") + "</p>"
    def pct(v):
        return "—" if v is None else f"{v:.2f}%"
    rows = {"All": cohort["cohort"], **cohort["breakdown"]}
    return html + table("Cohort by offer and channel · do not sum breakdowns",
        ["Segment", "Qualified visitors", "Buyers", "Orders", "Conversion", "USD after refunds",
         "Ratings", "Satisfied"], [(k, r["qualified"], r["buyers"], r["orders"], pct(r["conversion_pct"]),
         f'{r["net_sales_cents"]/100:.2f}', r["responses"], pct(r["satisfaction_pct"]) if r["responses"] >= 5 else "—")
         for k, r in rows.items()]) + "</html>"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", type=Path)
    parser.add_argument("--cohort", type=Path)
    parser.add_argument("--visitors", type=int)
    parser.add_argument("--decide", nargs=4, metavar=("OCID", "OFFER", "STAMP", "DECISION"))
    args = parser.parse_args()
    check()
    def connect(path, mode="ro"):
        return closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode="+mode, uri=True))
    with connect(Path(os.environ["GROWTH_REGISTER"]), "rw" if args.decide else "ro") as db:
        if args.decide:
            decide(db, *args.decide)
            return
        db.execute("BEGIN")
        cohort = score(args.cohort) if args.cohort else None
        if args.store:
            with connect(args.store) as store:
                store.execute("BEGIN")
                print(dashboard(db, store, cohort, args.visitors))
        else:
            print(dashboard(db, None, cohort, args.visitors))


if __name__ == "__main__":
    main()
