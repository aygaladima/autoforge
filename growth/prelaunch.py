"""Loopback pre-launch WSGI. Public mode requires separate authorization and a hardened TLS proxy."""
from contextlib import closing
import hashlib
from html import escape
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import parse_qsl
from wsgiref.simple_server import make_server, WSGIRequestHandler

from growth.channels import cipher, identity, suppress
from growth.desk import USD
from production.portfolio import PRODUCTS
from growth.listings import PREVIEWS, SAMPLES_BY_NAME
from growth.positioning import PITCH
from growth.sources import policy, endpoint


def page(title, content, public=False):
    robots = "index,follow" if public else "noindex,nofollow"
    return f"""<!doctype html><html lang=en><meta charset=utf-8><title>{escape(title)} · AutoForge</title>
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="{robots}">
    <style>body{{font:1.05rem/1.55 system-ui;color:#163638;background:#f5f7ef;margin:4% auto;width:92%;max-width:48rem}}
    h1{{line-height:1.15}}a{{color:#115952}}form,article{{background:white;border-radius:1rem;padding:1rem;margin:1rem 0}}
    button,input,textarea{{font:inherit;padding:.55rem;max-width:100%;box-sizing:border-box}}
    label{{display:block;margin:.7rem 0}}button{{background:#105949;color:white;border:0;border-radius:.4rem}}</style>
    <nav><a href="/">AutoForge</a> · <a href="/margin">Free pricing tool</a> · <a href="/withdraw">Withdraw</a></nav>
    <main><p>{"Pre-launch" if public else "Private rehearsal · use example.invalid addresses only"} · No checkout</p>
    <h1>{escape(title)}</h1>{content}</main></html>""".encode()


def offer(key):
    _, buyer, example, scope, lesson = PITCH[key]
    links = "".join(f'<p><a href="/sample/{name}">{caption} · sample PDF</a></p>'
                    for name, caption in PREVIEWS[key])
    return f"""<p>{buyer}</p><strong>Proposed USD {USD[key]/100:.2f}</strong>
    <article><h2>Worked example</h2><p>{example}</p><p>{lesson}</p>{links}<p>{scope}</p></article>
    <form method=post><h2>Join the waiting list</h2><label>Email <input type=email name=email required></label>
    <label><input type=checkbox name=consent required> I request AutoForge guide and availability emails
    about this offer. I can withdraw using my code at any time.</label>
    <button name=action value=join>Request updates</button></form>
    <form method=post><h2>Ask a question</h2><label>Reply address <input type=email name=email required></label>
    <label>Question · omit sensitive information <textarea name=question maxlength=600 required></textarea></label>
    <button name=action value=ask>Record enquiry</button></form>
    <p>Questions are stored for up to 30 days and do not subscribe you.
    Pending signups expire after seven days. Verified addresses are retained until withdrawal.
    A suppression identifier remains to prevent re-enrolment.</p>"""


def submit(db, key, data, mode, now):
    email = data["email"].strip().lower()
    if (mode == "synthetic") != email.endswith("@example.invalid"):
        raise ValueError
    person = identity(email)
    if data["action"] == "ask":
        question = data["question"].strip()
        if not 1 <= len(question) <= 600:
            raise ValueError
        ref = secrets.token_hex(12)
        payload = cipher().encrypt(json.dumps([email, question]).encode())
        db.execute("INSERT INTO enquiries VALUES(?,?,?,?,'new')", (ref, now, key, payload))
        return "enquiry", "Question recorded for review. Reference "+ref
    if data["action"] != "join" or data.get("consent") != "on":
        raise ValueError
    token = secrets.token_urlsafe(24)
    digest = hashlib.sha256(token.encode()).hexdigest()
    payload = cipher().encrypt(json.dumps([email, token]).encode())
    changed = db.execute("""INSERT INTO contacts VALUES(?,?,'pending',?,NULL,NULL,?,?)
        ON CONFLICT(id) DO UPDATE SET address=excluded.address,state='pending',requested=excluded.requested,
        token=excluded.token,offer=excluded.offer WHERE contacts.state='expired'""",
        (person,payload,now,digest,key)).rowcount
    return ("signup" if changed else None,
            "New requests require verification. Keep this withdrawal code for a new request. "
            "An existing subscription keeps its original code. <code>"+token+"</code>")


def route(db, env, headers, now):
    method, path = env["REQUEST_METHOD"], env["PATH_INFO"]
    rules = policy()
    if not isinstance(rules,dict):
        raise PermissionError
    approved = rules.get("prelaunch", {})
    public = bool(os.getenv("ACQUISITION_PUBLIC_ORIGIN"))
    origin = os.getenv("ACQUISITION_PUBLIC_ORIGIN", "http://127.0.0.1:8091")
    if public:
        if (not isinstance(approved,dict) or approved.get("origin") != origin
                or type(approved.get("expires")) is not int or approved["expires"] <= now
                or endpoint(origin+"/").path != "/"):
            raise PermissionError
        offers = approved.get("offers")
        if (not isinstance(offers,list) or not offers or len(offers)>len(USD)
                or any(not isinstance(k,str) or k not in USD for k in offers)
                or len(set(offers)) != len(offers)):
            raise PermissionError
        # Publication of a bundle needs explicit rights for each included original.
        licensed = approved.get("licensed_components",[])
        if (not isinstance(licensed,list) or any(not isinstance(k,str) or k not in PRODUCTS for k in licensed)
                or any(part not in licensed for k in offers if k in PRODUCTS
                       for part in PRODUCTS[k]["components"])):
            raise PermissionError
    mode = "public" if public else "synthetic"
    keys = [key for key in USD if not public or key in approved["offers"]]
    data = {}
    if method == "POST":
        if env.get("HTTP_ORIGIN") != origin or env.get("CONTENT_TYPE") != "application/x-www-form-urlencoded":
            raise PermissionError
        size = int(env["CONTENT_LENGTH"])
        if not 1 <= size <= 4096:
            raise ValueError
        body = env["wsgi.input"].read(size)
        pairs = parse_qsl(body.decode(), max_num_fields=6, strict_parsing=True, keep_blank_values=True)
        data = dict(pairs)
        if len(body) != size or len(data) != len(pairs):
            raise ValueError
    elif method != "GET":
        raise PermissionError
    cookie = SimpleCookie(env.get("HTTP_COOKIE",""))
    visitor = cookie["af_stats"].value if "af_stats" in cookie else ""
    if not re.fullmatch("[a-f0-9]{32}", visitor):
        visitor = ""
    def record(kind, key):
        if visitor and kind:
            db.execute("INSERT INTO visits VALUES(?,?,?,?,?)", (now,kind,key,visitor,mode))
    def html(title, body):
        return "text/html; charset=utf-8", page(title, body, public and method=="GET")
    if path == "/":
        if method == "POST":
            if data.get("stats") == "allow":
                visitor = secrets.token_hex(16)
            else:
                db.execute("DELETE FROM visits WHERE visitor=?", (visitor,))
                visitor = ""
            headers.append(("Set-Cookie",f"af_stats={visitor}; Path=/; HttpOnly; SameSite=Lax; Max-Age="
                            + ("2592000" if visitor else "0")+("; Secure" if public else "")))
        links = "".join(f'<article><a href="/offers/{k}">{PITCH[k][0]}</a> · USD {USD[k]/100:.2f}</article>'
                        for k in keys)
        return html("Business tools and templates", links+"""<form method=post>Optional measurement uses a
            30-day browser cookie. Page, sample and form events expire after 60 days.
            <button name=stats value=allow>Allow analytics</button>
            <button name=stats value=deny>Decline or withdraw</button></form>""")
    if path == "/withdraw":
        if method == "POST":
            suppress(db, data["token"].strip())
            return html("Withdrawal", "Matching requests have been suppressed.")
        return html("Withdraw updates", """<form method=post><label>Withdrawal code
            <input name=token required></label><button>Withdraw</button></form>""")
    if path == "/margin":
        result = ""
        if method == "POST":
            cost, margin = int(data["cost"]), int(data["margin"])
            if not 1 <= cost <= 99999999 or not 0 <= margin <= 99:
                raise ValueError
            result = f"Minimum USD {(cost*100+99-margin)//(100-margin)/100:.2f} before overhead and taxes."
        return html("Price for your gross margin", f"""<p>{result}</p><form method=post>
            <label>Cost in USD cents <input name=cost type=number min=1 required></label>
            <label>Margin percent <input name=margin type=number min=0 max=99 required></label>
            <button>Calculate</button></form>""")
    for key in keys:
        if path == "/offers/"+key:
            if method == "GET":
                record("view", key)
                return html(PITCH[key][0], offer(key))
            db.execute("BEGIN IMMEDIATE")
            if db.execute("""SELECT (SELECT count(*) FROM enquiries WHERE at>?) +
                (SELECT count(*) FROM contacts WHERE requested>?)""", (now-3600,now-3600)).fetchone()[0] >= 100:
                raise PermissionError
            kind, result = submit(db,key,data,mode,now)
            record(kind,key)
            return html("Request received", result)
        for name, _ in PREVIEWS[key]:
            if path == "/sample/"+name and method == "GET":
                record("preview",key)
                return "application/pdf", SAMPLES_BY_NAME[name].read_bytes()
    raise ValueError


def application(env, start_response):
    headers = [("Cache-Control","no-store"), ("Referrer-Policy","same-origin"),
               ("X-Content-Type-Options","nosniff"),
               ("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")]
    try:
        path = Path(os.environ["GROWTH_REGISTER"]).resolve(strict=True)
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
            mime, body = route(db, env, headers, int(time.time()))
        status = "200 OK"
    except (KeyError, ValueError, PermissionError, UnicodeError):
        status, mime, body = "400 Bad Request", "text/plain", b"Check request or availability."
    except (OSError, sqlite3.Error):
        status, mime, body = "503 Service Unavailable", "text/plain", b"Unavailable"
    start_response(status, headers+[("Content-Type",mime)])
    return [body]


if __name__ == "__main__":
    class Quiet(WSGIRequestHandler):
        def log_message(self, *args):
            pass
    with make_server("127.0.0.1", 8091, application, handler_class=Quiet) as server:
        server.serve_forever()
