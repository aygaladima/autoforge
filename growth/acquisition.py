"""Generate a private editorial pack or score one aggregate 30-day cohort."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import shutil

from growth.desk import check, USD
from growth.discovery import GUIDES
from growth.listings import PREVIEWS
from growth.positioning import PITCH

CHANNELS = ("search", "linkedin", "community", "referral", "direct", "unknown")
FIELDS = ("offer", "channel", "qualified", "buyers", "orders", "refund_cents", "responses", "satisfied")
TARGETS = dict(qualified=300, conversion_pct=2, net_sales_cents=4500, satisfaction_pct=80, responses=5)


def build(folder):
    check()
    folder.mkdir(mode=0o700)
    with (folder / "cohort.csv").open("x", newline="") as f:
        csv.writer(f).writerow(FIELDS)
    index = ["# AutoForge · private review only", "No publishing, contact or payments. All prices in USD."]
    for path, (title, summary, key, label, body) in GUIDES.items():
        search, buyer, example, scope, post = PITCH[key]
        price = f"USD {USD[key]/100:.2f}"
        links = []
        for name, caption in PREVIEWS[key]:
            pdf = name + ".pdf"
            shutil.copyfile(Path(__file__).resolve().parents[1] / "production/previews" / pdf, folder / pdf)
            links.append(f"[{caption}]({pdf})")
        index.append(f"- [{search}]({key}.md) · {price}")
        body = body.replace('href="/tools/price"', 'href="http://127.0.0.1:8090/tools/price"')
        body = body.replace('href="/tools"', 'href="http://127.0.0.1:8090/tools"')
        text = f"""# {search}

{buyer} {scope}

**Proposed price per order · {price}**. Private test only. Payment processing is disabled.

{example}

{' · '.join(links)}

## Search article

{title}

{summary}

{body}

Local review route `{path}` leads to `/offers/{key}`. Replace private paths only after public approval.

## LinkedIn draft for an owner account

{post}

I work on AutoForge. Our {price} template is in private review. {scope}

## Community answer for a relevant public question

Disclosure — I work on AutoForge. {post}

## Demonstration script

Open the sample above. Show this example — {example} Explain the limit — {scope}
Finish with the proposed price of {price} and the software requirement. Do not show account details.
"""
        (folder / (key + ".md")).write_text(text, encoding="utf-8")
    (folder / "INDEX.md").write_text("\n\n".join(index), encoding="utf-8")


def summarize(total):
    def pct(n, d):
        return 100 * total[n] / total[d] if total[d] else None
    return dict(**total, conversion_pct=pct("buyers", "qualified"),
                satisfaction_pct=pct("satisfied", "responses"))


def score(path):
    check()
    if path.stat().st_size > 32768:
        raise ValueError("Aggregate CSV only")
    seen, groups = set(), {}
    overall = Counter()
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        if tuple(next(rows, ())) != FIELDS:
            raise ValueError("Wrong CSV header")
        for row in rows:
            if len(row) != len(FIELDS):
                raise ValueError("Wrong column count")
            key, channel, *values = row
            if key not in USD or channel not in CHANNELS or (key, channel) in seen:
                raise ValueError("Unknown or repeated segment")
            seen.add((key, channel))
            if any(not v.isascii() or not v.isdecimal() or len(v) > 12 for v in values):
                raise ValueError("Use unsigned whole counts")
            q, buyers, orders, refunds, responses, positive = map(int, values)
            gross = orders * USD[key]
            if (buyers > q or buyers > orders or bool(buyers) != bool(orders)
                    or refunds > gross or not positive <= responses <= buyers):
                raise ValueError("Inconsistent cohort")
            metrics = dict(zip(FIELDS[2:], map(int, values)))
            metrics.update(gross_cents=gross, net_sales_cents=gross-refunds)
            overall.update(metrics)
            for group in (key, channel):
                groups.setdefault(group, Counter()).update(metrics)
    if not seen:
        raise ValueError("No observations supplied")
    result = summarize(overall)
    met = {k: None if result[k] is None else result[k] >= goal for k, goal in TARGETS.items()}
    if not met["responses"]:
        met["satisfaction_pct"] = None
    return dict(source="operator-supplied aggregates, unverified", targets=TARGETS, met=met,
                cohort=result, breakdown={k: summarize(v) for k, v in groups.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["build", "score"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "build":
            build(args.path)
        else:
            print(json.dumps(score(args.path), indent=2))
    except (OSError, ValueError, csv.Error):
        raise SystemExit("Check disabled provider settings, new folder or aggregate cohort CSV. See PHASE6.md.") from None
