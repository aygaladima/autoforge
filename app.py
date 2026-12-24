"""Loopback-only demonstration API."""
import hmac
import sqlite3
from pathlib import Path
from integration import application, reports
from artifacts import MIME
from payments import reconcile, StripeTest
from production.requirements import decode_requirements
from core import digest, uid
import json
import os
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from jsonschema import ValidationError

from core import simulate


def handler(store, admin, key, viewer=None, stripe=None):
    secrets_set = [v for v in (admin, key, viewer, stripe) if v is not None]
    if len(set(secrets_set)) != len(secrets_set) or any(len(v) < 32 or not v.isascii() for v in secrets_set):
        raise ValueError("Use unique high entropy secrets")
    if min(len(admin), len(key)) < 32 or admin == key:
        raise ValueError("Set distinct random admin and provider secrets")

    sessions = {}
    failures = {}

    class API(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *args):
            pass  # Never log request paths or credentials.

        def reply(self, status, data):
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def asset(self, name, mime):
            data = (Path(__file__).parent / "ui" / name).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def dispatch(self):
            route = self.command, self.path
            auth = self.headers.get("Authorization", "")
            now = time.time()
            addr = self.client_address[0]
            try:
                if len(self.headers.get_all("Authorization", [])) > 1 or "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length", [])) > 1:
                    raise ValueError()
                if route == ("GET", "/favicon.ico"):
                    self.send_response(204)
                    self.end_headers()
                    return
                if route == ("GET", "/admin"):
                    return self.asset("index.html", "text/html")
                if route == ("GET", "/admin.js"):
                    return self.asset("admin.js", "text/javascript")
                if route == ("GET", "/admin.css"):
                    return self.asset("admin.css", "text/css")
                if len([t for t in failures.get(addr, []) if now-t < 60]) >= 12:
                    return self.reply(429, {})
                if route == ("POST", "/stripe-test") and stripe:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 65536 or "Transfer-Encoding" in self.headers:
                        raise ValueError()
                    applied = reconcile(store, StripeTest(), self.rfile.read(size),
                                        self.headers.get("Stripe-Signature", ""), stripe)
                    return self.reply(200, {"applied": applied})
                if route == ("POST", "/webhook"):
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 4096 or "Transfer-Encoding" in self.headers:
                        raise ValueError()
                    applied = store.webhook(self.rfile.read(size),
                                            self.headers.get("X-Signature", ""), key.encode())
                    return self.reply(200, {"applied": applied})
                if self.command == "GET" and self.path.startswith("/download/"):
                    if not auth.startswith("Bearer "):
                        raise PermissionError()
                    meta = store.db.execute("SELECT ext,sha FROM artifacts WHERE oid=?", (self.path[10:],)).fetchone()
                    if not meta:
                        raise PermissionError()
                    ext, sha = meta
                    data = store.download(self.path[10:], auth[7:])
                    if ext == "txt":
                        return self.reply(200, {"content": data.decode()})
                    self.send_response(200)
                    self.send_header("Content-Type", MIME[ext])
                    self.send_header("Content-Disposition", 'attachment; filename="autoforge.' + ext + '"')
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("X-Artifact-SHA256", sha)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return self.wfile.write(data)
                operator = hmac.compare_digest(auth, "Bearer " + admin)
                reader = viewer and hmac.compare_digest(auth, "Bearer " + viewer)
                for sid in list(sessions):
                    if sessions[sid][1] <= now:
                        del sessions[sid]
                if route == ("POST", "/session") and (operator or reader):
                    if len(sessions) >= 100:
                        return self.reply(429, {})
                    session = secrets.token_urlsafe(32)
                    sessions[digest("Bearer "+session)] = operator, now+900
                    return self.reply(200, {"session": session})
                if digest(auth) in sessions:
                    operator = sessions[digest(auth)][0]
                    reader = True
                    if route == ("POST", "/logout"):
                        del sessions[digest(auth)]
                        return self.reply(200, {})
                if route == ("GET", "/overview") and (operator or reader):
                    return self.reply(200, dict(operator=operator, health=store.health(),
                        orders=store.dashboard(), reports=reports(store), offers=[dict(kind=k, **v) for (k, _), v in store.offers.items()]))
                if not operator:
                    raise PermissionError()
                if route == ("GET", "/"):
                    return self.reply(200, store.dashboard())
                if route == ("POST", "/orders"):
                    kind = self.headers.get("X-Kind", "product")
                    offer = self.headers.get("X-Offer", "p1")
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 <= size <= 4096:
                        raise ValueError()
                    fields = decode_requirements(offer, self.rfile.read(size)) if size else None
                    return self.reply(201, store.create({"id": uid()}, kind, offer, fields))
                if self.command == "POST" and self.path.startswith("/recover/"):
                    store.recover(self.path[9:])
                    return self.reply(200, {})
                if route == ("POST", "/simulate"):
                    return self.reply(201, {"id": simulate(store, key.encode(), self.headers.get("X-Kind", "product"), self.headers.get("X-Offer", "p1"))})
                if self.command == "POST" and self.path.startswith("/approve/"):
                    return self.reply(200, {"token": store.approve(self.path[9:])})
                if self.command == "POST" and self.path.startswith("/retry/"):
                    store.requeue(self.path[7:])
                    return self.reply(200, {})
                self.reply(404, {})
            except PermissionError:
                failures[addr] = [t for t in failures.get(addr, []) if now-t < 60] + [now]
                with store.db:
                    store.db.execute("INSERT INTO activity(id,category,detail) VALUES(?, 'security','denied')", (uid(),))
                self.reply(403, {})
            except sqlite3.Error:
                self.reply(503, {})
            except (ValueError, ValidationError, TypeError, RecursionError, KeyError, AttributeError):
                self.reply(400, {})

        def handle_route(self):
            try:
                self.dispatch()
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        do_GET = do_POST = handle_route

    return API


if __name__ == "__main__":
    os.umask(0o077)
    store = application(os.getenv("DB", "sandbox.db"))
    mode = sys.argv[1]
    if mode == "shop":
        from growth.web import Shop
        with Shop(8090, True, store, os.getenv("BIND", "127.0.0.1")) as shop:
            shop.serve_forever()
    elif mode == "worker":
        while True:
            if not store.tick():
                time.sleep(1)
    elif mode == "health":
        health = store.health()
        print(json.dumps(health))
        sys.exit(0 if health["worker"] and not health["failed"] else 1)
    elif mode == "serve":
        api = handler(store, os.environ["ADMIN"], os.environ["PROVIDER"],
                      os.getenv("VIEWER"), os.getenv("STRIPE_TEST_SECRET"))
        HTTPServer((os.getenv("BIND", "127.0.0.1"), 8080), api).serve_forever()
    elif mode == "demo":
        oid = simulate(store, secrets.token_bytes(32))
        while store.work():
            pass
        print(store.download(oid, store.approve(oid)).decode())
        print(store.dashboard())
    else:
        raise SystemExit("Choose demo, worker, shop, health or serve")
