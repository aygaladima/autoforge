"""Owner-approved RSS/Atom and OCDS inputs. Never follow links in feed items."""
from datetime import datetime
from email.utils import parsedate_to_datetime
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
from urllib.parse import urlsplit

from defusedxml import ElementTree
from growth.outreach import enabled
from growth.research import TERMS, latest_releases

LIMIT = 1048576
SEGMENTS = dict(pricing="retail", planner="makers", brief="freelance", billing="services",
                cash13="small business", reorder="retail", followup="consulting",
                collections="freelance", operations="small business")


def policy():
    path = os.getenv("ACQUISITION_POLICY_FILE")
    return json.loads(Path(path).read_text()) if path else {}


def endpoint(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.netloc != parts.hostname
            or parts.query or parts.fragment or not url.isascii() or len(url) > 512
            or not re.fullmatch(r"[a-z0-9.-]+", parts.hostname)
            or not re.fullmatch(r"/[A-Za-z0-9._~/-]*", parts.path)):
        raise ValueError("Use an exact credential-free HTTPS URL")
    return parts


def connection(url):
    parts = endpoint(url)
    # Connect to the validated address while preserving TLS hostname verification.
    addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Public hosts only")
    conn = http.client.HTTPSConnection(parts.hostname, timeout=8, context=ssl.create_default_context())
    ip = addresses[0][4][0]
    conn._create_connection = lambda addr, timeout, source_address: socket.create_connection(
        (ip, 443), timeout, source_address)
    return conn


class Delay(Exception):
    pass


def fetch(url, now):
    rule = policy().get("feeds", {}).get(url)
    if not rule or now >= rule["expires"]:
        raise PermissionError("Missing or expired host authorization")
    headers = {"User-Agent": "AutoForge/1.0 feed reader", "Accept-Encoding": "identity"}
    if "token_file" in rule:
        headers["Authorization"] = "Bearer " + Path(rule["token_file"]).read_text().strip()
    conn = connection(url)
    try:
        conn.request("GET", endpoint(url).path, headers=headers)
        res = conn.getresponse()
        if res.status in (429, 503) or res.getheader("Retry-After"):
            delay = res.getheader("Retry-After", "86400")
            try:
                seconds = int(delay) if delay.isdecimal() else int(parsedate_to_datetime(delay).timestamp()) - now
            except (ValueError,TypeError,OverflowError):
                seconds = 86400
            raise Delay(max(3600, seconds))
        if res.status in (401,403):
            raise PermissionError
        if res.status != 200:
            raise ValueError("Feed unavailable")
        return res.read(LIMIT+1)
    finally:
        conn.close()


def entries(raw, kind, now):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("Empty or oversized feed")
    if kind == "ocds":
        for ocid, (date, release) in latest_releases(raw, "contracts-finder").items():
            tender = release["tender"]
            end = tender.get("tenderPeriod", {}).get("endDate")
            deadline = now + 7*86400
            if end:
                dt = datetime.fromisoformat(end)
                if not dt.tzinfo:
                    raise ValueError
                deadline = int(dt.timestamp())
            yield ocid, int(date.timestamp()), tender["status"] == "active", deadline, (
                tender.get("title", "") + " " + tender.get("description", ""))
        return
    root = ElementTree.fromstring(raw, forbid_dtd=True)
    if root.tag.split("}")[-1] not in ("rss", "feed", "RDF"):
        raise ValueError("Expected RSS or Atom")
    for node in root.iter():
        if node.tag.split("}")[-1] in ("item", "entry"):
            fields = {child.tag.split("}")[-1]: "".join(child.itertext()).strip() for child in node}
            uid = fields.get("guid") or fields.get("id") or node.findtext("link")
            if not uid or not fields.get("title"):
                continue
            stamp = fields.get("updated") or fields.get("published")
            date = datetime.fromisoformat(stamp) if stamp else (
                parsedate_to_datetime(fields["pubDate"]) if "pubDate" in fields else None)
            if date and not date.tzinfo:
                raise ValueError
            revision = int(date.timestamp()) if date else 0
            yield uid, revision, True, (revision or now) + 14*86400, " ".join(
                fields.get(k, "") for k in ("title", "description", "summary"))


def register(db, name, kind, url, interval, terms, expires):
    if (not re.fullmatch("[a-z0-9-]{1,40}", name) or kind not in ("fixture", "rss", "ocds")
            or not 3600 <= interval <= 604800 or not 8 <= len(terms) <= 300):
        raise ValueError("Check source, minimum hourly interval and reuse evidence")
    if kind == "fixture":
        url = "fixture"
    else:
        endpoint(url)
    with db:
        db.execute("INSERT INTO sources(name,kind,url,interval,terms,expires) VALUES(?,?,?,?,?,?)",
                   (name, kind, url, interval, terms, expires))
        db.execute("INSERT INTO log(action,subject,result) VALUES('register',?,'disabled')", (name,))


def ingest(db, name, kind, raw, now):
    found = 0
    for i, (uid, stamp, active, deadline, text) in enumerate(entries(raw, kind, now)):
        if i >= 500 or stamp > now+300:
            raise ValueError("Check clock or feed size")
        normalized = " ".join(text.casefold().split())
        token = hashlib.sha256(uid.strip().encode()).hexdigest()
        # Preserve a tombstone even for withdrawn or no-longer-relevant revisions.
        domain = "synthetic" if kind == "fixture" else "import"
        old = db.execute("SELECT stamp FROM leads WHERE domain=? AND token=?", (domain, token)).fetchone()
        if old and stamp <= old[0]:
            continue
        hits = {k: [t for t in terms if re.search(r"\b"+re.escape(t)+r"\b", normalized)]
                for k, terms in TERMS.items()}
        key = max(hits, key=lambda k: len(hits[k]))
        if not old and not hits[key] and kind != "ocds":
            continue
        intent = bool(re.search(r"\b(need|seeking|request|wanted|looking for|require)\b", normalized))
        points = min(100, 45*len(hits[key]) + 25*intent) if active and hits[key] else 0
        # URLs and free-form IDs are represented by a digest. Resolve them against the permitted source.
        db.execute("""INSERT OR REPLACE INTO leads VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (domain, token, name, stamp, now, deadline, key, SEGMENTS[key.split("-")[0]],
                    points, ", ".join(hits[key]), uid[:180] if re.fullmatch(r"[a-zA-Z0-9_-]{1,180}", uid)
                    else token[:16], "screened-in" if points>=70 else "candidate" if points else "closed"))
        found += points > 0
    return found


def poll(db, name, now):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT kind,url,interval,attempts FROM sources WHERE name=? AND active=1
            AND due<=? AND expires>? AND attempts<3""", (name, now, now)).fetchone()
        if not row or not enabled(db, "global"):
            return
        kind, url, interval, attempts = row
        wait = interval * 2**attempts
        # Reserve before I/O. A crash consumes the attempt and cannot bypass the minimum interval.
        db.execute("UPDATE sources SET attempts=attempts+1,due=? WHERE name=?", (now+wait, name))
        job = db.execute("INSERT INTO history(at,task,state) VALUES(?,?,'running')", (now,name)).lastrowid
    try:
        raw = (b'<rss><channel><item><guid>demo-1</guid><title>Need an invoice tracker</title>'
               b'</item></channel></rss>') if kind == "fixture" else fetch(url, now)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not enabled(db, "global") or not db.execute(
                    "SELECT active FROM sources WHERE name=?", (name,)).fetchone()[0]:
                raise PermissionError
            count = ingest(db, name, kind, raw, now)
            db.execute("UPDATE sources SET attempts=0,due=? WHERE name=?", (now+interval, name))
            db.execute("UPDATE history SET state='ok',matches=? WHERE id=?", (count, job))
    except Exception as exc:
        if isinstance(exc, Delay):
            wait = max(wait, min(exc.args[0], 10**12))
        with db:
            if isinstance(exc,PermissionError):
                db.execute("UPDATE sources SET attempts=3 WHERE name=?", (name,))
            db.execute("UPDATE sources SET due=? WHERE name=?", (now+wait, name))
            db.execute("UPDATE history SET state=? WHERE id=?", (type(exc).__name__, job))
