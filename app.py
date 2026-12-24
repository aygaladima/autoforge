"""Loopback-only demonstration API."""
import hmac
import sqlite3
from pathlib import Path
from adapters import stripe_test
import json
import os
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from jsonschema import ValidationError

from core import Store, SAMPLES, simulate


def handler(store, admin, key, viewer=None, stripe=None):
    secrets_set = [v for v in (admin, key, viewer, stripe) if v is not None]
    if len(set(secrets_set)) != len(secrets_set) or any(len(v) < 32 or not v.isascii() for v in secrets_set):
        raise ValueError("Use unique high entropy secrets")
    if min(len(admin), len(key)) < 32 or admin == key:
        raise ValueError("Set distinct random admin and provider secrets")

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
            try:
                if route == ("GET", "/admin"):
                    return self.asset("index.html", "text/html")
                if route == ("GET", "/admin.js"):
                    return self.asset("admin.js", "text/javascript")
                if route == ("GET", "/admin.css"):
                    return self.asset("admin.css", "text/css")
                if route == ("POST", "/stripe-test") and stripe:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 65536 or "Transfer-Encoding" in self.headers:
                        raise ValueError()
                    event = stripe_test(self.rfile.read(size), self.headers.get("Stripe-Signature", ""), stripe)
                    return self.reply(200, {"applied": store.record_verified(event)})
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
                    data = store.download(self.path[10:], auth[7:])
                    return self.reply(200, {"content": data.decode()})
                operator = hmac.compare_digest(auth, "Bearer " + admin)
                if route == ("GET", "/overview") and (operator or (viewer and hmac.compare_digest(auth, "Bearer " + viewer))):
                    return self.reply(200, dict(operator=operator, health=store.health(),
                        orders=store.dashboard(), offers=[dict(kind=k, **v) for (k, _), v in store.offers.items()]))
                if not operator:
                    raise PermissionError()
                if route == ("GET", "/"):
                    return self.reply(200, store.dashboard())
                if route == ("POST", "/orders"):
                    return self.reply(201, store.create(SAMPLES["customer"]))
                if route == ("POST", "/simulate"):
                    return self.reply(201, {"id": simulate(store, key.encode(), self.headers.get("X-Kind", "product"), self.headers.get("X-Offer", "p1"))})
                if self.command == "POST" and self.path.startswith("/approve/"):
                    return self.reply(200, {"token": store.approve(self.path[9:])})
                if self.command == "POST" and self.path.startswith("/retry/"):
                    store.requeue(self.path[7:])
                    return self.reply(200, {})
                self.reply(404, {})
            except PermissionError:
                self.reply(403, {})
            except sqlite3.Error:
                self.reply(503, {})
            except (ValueError, ValidationError, TypeError, RecursionError, KeyError, AttributeError):
                self.reply(400, {})

        do_GET = do_POST = dispatch

    return API


if __name__ == "__main__":
    os.umask(0o077)
    store = Store(os.getenv("DB", "sandbox.db"))
    mode = sys.argv[1]
    if mode == "worker":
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
        raise SystemExit("Choose demo, worker, health or serve")
