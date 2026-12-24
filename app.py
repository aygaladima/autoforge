"""Loopback-only demonstration API."""
import hmac
import json
import os
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from jsonschema import ValidationError

from core import Store, SAMPLES, simulate


def handler(store, admin, key):
    if min(len(admin), len(key)) < 32 or admin == key:
        raise ValueError("Set distinct random admin and provider secrets")

    class API(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Never log request paths or credentials.

        def reply(self, status, data):
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def dispatch(self):
            route = self.command, self.path
            auth = self.headers.get("Authorization", "")
            try:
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
                if not hmac.compare_digest(auth, "Bearer " + admin):
                    raise PermissionError()
                if route == ("GET", "/"):
                    return self.reply(200, store.dashboard())
                if route == ("POST", "/orders"):
                    return self.reply(201, store.create(SAMPLES["customer"]))
                if route == ("POST", "/simulate"):
                    return self.reply(201, {"id": simulate(store, key.encode())})
                if self.command == "POST" and self.path.startswith("/approve/"):
                    return self.reply(200, {"token": store.approve(self.path[9:])})
                if self.command == "POST" and self.path.startswith("/retry/"):
                    store.requeue(self.path[7:])
                    return self.reply(200, {})
                self.reply(404, {})
            except PermissionError:
                self.reply(403, {})
            except (ValueError, ValidationError, TypeError, RecursionError):
                self.reply(400, {})

        do_GET = do_POST = dispatch

    return API


if __name__ == "__main__":
    os.umask(0o077)
    store = Store(os.getenv("DB", "sandbox.db"))
    mode = sys.argv[1]
    if mode == "worker":
        while True:
            if not store.work():
                time.sleep(1)
    elif mode == "serve":
        api = handler(store, os.environ["ADMIN"], os.environ["PROVIDER"])
        HTTPServer(("127.0.0.1", 8080), api).serve_forever()
    elif mode == "demo":
        oid = simulate(store, secrets.token_bytes(32))
        while store.work():
            pass
        print(store.download(oid, store.approve(oid)).decode())
        print(store.dashboard())
    else:
        raise SystemExit("Choose demo, worker or serve")
