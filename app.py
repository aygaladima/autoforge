"""Loopback-only demonstration API."""
import trial
import access
import readiness
import payments
import settlement
import merchant
import operations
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


def handler(store, admin, key, viewer=None, stripe=None, *, restricted=False, paystack=None):
    if trial.managed() and (not restricted or stripe or paystack or
            any(k.startswith(("PAYSTACK", "NGN_", "STRIPE")) for k in os.environ)):
        raise PermissionError("A2 requires private mode without payment configuration")
    secrets_set = [v for v in (admin, key, viewer, stripe) if v is not None]
    if len(set(secrets_set)) != len(secrets_set) or any(len(v) < 32 or not v.isascii() for v in secrets_set):
        raise ValueError("Use unique high entropy secrets")
    if min(len(admin), len(key)) < 32 or admin == key:
        raise ValueError("Set distinct random admin and provider secrets")

    if paystack and (not restricted or not paystack.startswith("sk_test_")):
        raise ValueError("Paystack requires isolated test mode")
    fixture = paystack if os.getenv("PAYSTACK_USD_TEST") == "confirmed" else None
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

        def raw(self):
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Expected bounded body")
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError()
            return data

        def payload(self):
            from pricing import unique
            data = json.loads(self.raw(),object_pairs_hook=unique)
            if type(data) is not dict:
                raise ValueError("Expected JSON object")
            return data

        def dispatch(self):
            live = merchant.live() if restricted else None
            paystack = (live or fixture or merchant.enabled(store.db)) if restricted else None
            modes = ["USD"] if paystack else []
            route = self.command, self.path
            auth = self.headers.get("Authorization", "")
            now = time.time()
            edge = restricted and os.getenv("TRUST_EDGE") == "1"
            addr = self.headers.get("X-Forwarded-For", self.client_address[0]) if edge else self.client_address[0]
            customer_only = edge and self.headers.get("X-Customer-Only") != "no"
            try:
                if len(self.headers.get_all("Authorization", [])) > 1 or "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length", [])) > 1:
                    raise ValueError()
                if route == ("GET","/monitor") and edge and not customer_only:
                    result = readiness.report(store)
                    return self.reply(200 if result["ok"] else 503,result)
                if route == ("GET", "/favicon.ico"):
                    self.send_response(204)
                    self.end_headers()
                    return
                if restricted and self.command == "GET" and self.path in ("/", "/shop.js", "/shop.css"):
                    name, mime = {"/": ("shop.html","text/html"), "/shop.js": ("shop.js","text/javascript"),
                                  "/shop.css": ("shop.css","text/css")}[self.path]
                    return self.asset(name, mime)
                if route == ("GET", "/admin"):
                    return self.asset("index.html", "text/html")
                if route == ("GET", "/admin.js"):
                    return self.asset("admin.js", "text/javascript")
                if route == ("GET", "/admin.css"):
                    return self.asset("admin.css", "text/css")
                if len([t for t in failures.get(addr, []) if now-t < 60]) >= 12:
                    return self.reply(429, {})
                if restricted and route == ("POST", "/login"):
                    data = self.payload()
                    token = access.login(store.db, data["login"],data["password"],data.get("code",""),addr,customer_only)
                    return self.reply(200, {"session":token})
                actor = access.identify(store.db, auth) if restricted else None
                if actor and customer_only and actor["role"] != "customer":
                    raise PermissionError()
                if actor and route == ("POST", "/logout"):
                    with store.db:
                        store.db.execute("DELETE FROM sessions WHERE hash=?", (access.fingerprint(auth[7:]),))
                        access.audit(store.db, actor["id"], "logout")
                    return self.reply(200, {})
                if route == ("POST", "/paystack-live" if live else "/paystack-test") and paystack:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 65536 or len(self.headers.get_all("X-Paystack-Signature", [])) != 1:
                        raise ValueError()
                    raw = self.rfile.read(size)
                    if len(raw) != size:
                        raise ValueError()
                    applied = payments.webhook(store,raw,self.headers["X-Paystack-Signature"],paystack)
                    return self.reply(200, {"applied":applied})
                if route == ("POST", "/stripe-test") and stripe:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 65536 or "Transfer-Encoding" in self.headers:
                        raise ValueError()
                    applied = reconcile(store, StripeTest(), self.rfile.read(size),
                                        self.headers.get("Stripe-Signature", ""), stripe)
                    return self.reply(200, {"applied": applied})
                if route == ("POST", "/webhook") and not restricted:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 4096 or "Transfer-Encoding" in self.headers:
                        raise ValueError()
                    applied = store.webhook(self.rfile.read(size),
                                            self.headers.get("X-Signature", ""), key.encode())
                    return self.reply(200, {"applied": applied})
                automatic = restricted and self.command == "POST"
                if (self.command == "GET" or automatic) and self.path.startswith("/download/"):
                    # Consume the shop's bounded POST body before sending a one-use file.
                    # Closing a socket with unread request bytes can reset a large transfer.
                    if automatic and self.headers.get("Content-Length", "0") != "0":
                        if self.payload():
                            raise ValueError("Unexpected download fields")
                    if not auth.startswith("Bearer "):
                        raise PermissionError()
                    meta = store.db.execute("SELECT ext,sha FROM artifacts WHERE oid=?", (self.path[10:],)).fetchone()
                    if not meta:
                        raise PermissionError()
                    ext, sha = meta
                    if restricted:
                        if not actor or actor["role"] != "customer":
                            raise PermissionError()
                        data = store.download(self.path[10:],self.headers.get("X-Grant",""),actor["id"],
                                              automatic=automatic)
                    else:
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
                if route == ("POST", "/hosting-stop"):
                    if not restricted or not actor or actor["role"] != "owner" or self.payload() != {"confirm":"STOP"}:
                        raise PermissionError()
                    import owner
                    trial.request_stop()
                    owner.emergency(store.db)
                    return self.reply(200, {})
                if actor and route == ("POST", "/controls"):
                    change = self.payload()
                    access.control(store.db,actor,change["name"],change["value"])
                    return self.reply(200,{})
                customer = actor and actor["role"] == "customer"
                if customer:
                    if self.command == "POST":
                        access.throttle(store.db,"account:"+actor["id"],12,int(now))
                    if route == ("POST","/support"):
                        data = self.payload()
                        return self.reply(201, {"ticket": operations.ticket(store,actor,data["id"],data["topic"])})
                    if route == ("GET","/catalogue"):
                        def record(detail):
                            with store.db:
                                store.db.execute("INSERT INTO activity(id,category,detail) VALUES(?, 'studio-request', ?)",
                                                 (uid(), detail))
                        if "X-Preview" in self.headers:
                            from growth.listings import preview
                            slug = self.headers["X-Preview"]
                            data = preview(store, slug)
                            record(slug)
                            self.send_response(200)
                            self.send_header("Content-Type", "application/pdf")
                            self.send_header("Content-Disposition", "attachment")
                            self.send_header("Content-Length", str(len(data)))
                            self.send_header("X-Content-Type-Options", "nosniff")
                            self.send_header("Cache-Control", "no-store")
                            self.end_headers()
                            return self.wfile.write(data)
                        offers = operations.catalogue(store,modes)
                        record("catalogue")
                        return self.reply(200, offers)
                    if route == ("GET","/my-orders"):
                        rows = store.db.execute("""SELECT o.id,o.offer_id,o.status,o.amount,o.currency,
                            c.state AS checkout,coalesce(a.ext,f.format) AS format FROM orders o
                            LEFT JOIN checkout c ON c.oid=o.id LEFT JOIN artifacts a ON a.oid=o.id
                            LEFT JOIN output_format f ON f.oid=o.id
                            WHERE o.customer_id=? ORDER BY o.rowid DESC LIMIT 100""",(actor["id"],))
                        return self.reply(200, [dict(row,automatic=row["status"]=="ready" and
                            operations.releasable(store,row["id"],actor["id"])) for row in rows])
                    if route == ("POST","/checkout") and paystack:
                        data = self.payload()
                        owned = store.db.execute("SELECT currency FROM orders WHERE id=? AND customer_id=?",
                                                 (data["id"],actor["id"])).fetchone()
                        if not owned or owned[0] not in modes:
                            raise PermissionError()
                        url = payments.initialize(store,data["id"],actor["id"],data["email"],paystack)
                        return self.reply(200, {"url":url})
                    if route != ("POST","/orders"):
                        raise PermissionError()
                operator = not restricted and hmac.compare_digest(auth, "Bearer " + admin)
                reader = not restricted and viewer and hmac.compare_digest(auth, "Bearer " + viewer)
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
                if actor:
                    operator = actor["role"] in ("operator","owner")
                    reader = actor["role"] == "viewer"
                    if operator and self.command == "POST":
                        with store.db:
                            access.audit(store.db,actor["id"],"request "+self.path.split("/")[1][:32])
                if route == ("GET", "/overview") and (operator or reader):
                    return self.reply(200, dict(operator=operator, restricted=restricted, paused=store.paused(),
                        hosting=trial.status() if actor and actor["role"] == "owner" else None,
                        owner=bool(actor and actor["role"] == "owner"), health=store.operational_health(),
                        orders=store.dashboard(), reports=reports(store), offers=[
                            dict(kind=k, enabled=store.offered(key), **v)
                            for (k, key), v in store.offers.items()]))
                if not operator and not customer:
                    raise PermissionError()
                if route == ("POST","/payment-window") and actor and restricted:
                    merchant.select(store.db,actor,self.payload()["allow"])
                    return self.reply(200,{})
                if route == ("POST","/payment-case") and actor and restricted:
                    data = self.payload()
                    settlement.decide(store,actor,data["case"],data["outcome"],data["order"])
                    return self.reply(200,{})
                if route == ("POST","/resolve") and actor and operator:
                    operations.resolve(store,actor,self.payload()["ticket"])
                    return self.reply(200,{})
                if route == ("POST","/reconcile") and paystack:
                    applied = payments.verify_reference(store,self.payload()["id"],paystack)
                    return self.reply(200, {"applied":applied})
                if route == ("GET", "/"):
                    return self.reply(200, store.dashboard())
                if route == ("POST", "/orders"):
                    kind = self.headers.get("X-Kind", "product")
                    offer = self.headers.get("X-Offer", "p1")
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 <= size <= 4096:
                        raise ValueError()
                    fields = decode_requirements(offer, self.raw()) if size else None
                    if restricted and not store.offered(offer):
                        raise PermissionError()
                    if restricted and offer in ("p1","s1"):
                        raise ValueError("No fixtures")
                    who = actor["id"] if customer else uid()
                    if restricted and not customer:
                        raise PermissionError()
                    for header in ("X-Currency","X-Expected-Amount","X-Format","X-Offer","X-Kind","Idempotency-Key"):
                        if len(self.headers.get_all(header, [])) > 1:
                            raise ValueError("Ambiguous order headers")
                    currency = self.headers.get("X-Currency","USD") if restricted else "USD"
                    expected = self.headers.get("X-Expected-Amount")
                    if currency != "USD":
                        raise ValueError("USD only")
                    return self.reply(201, store.create({"id": who}, kind, offer, fields,
                                                        output=self.headers.get("X-Format"), currency=currency, expected=expected,
                                                        request_key=self.headers.get("Idempotency-Key")))
                if self.command == "POST" and self.path.startswith("/recover/"):
                    store.recover(self.path[9:])
                    return self.reply(200, {})
                if route == ("POST", "/simulate") and not restricted:
                    return self.reply(201, {"id": simulate(store, key.encode(), self.headers.get("X-Kind", "product"), self.headers.get("X-Offer", "p1"))})
                if self.command == "POST" and self.path.startswith("/approve/"):
                    return self.reply(200, {"token": store.approve(self.path[9:])})
                if self.command == "POST" and self.path.startswith("/retry/"):
                    store.requeue(self.path[7:])
                    return self.reply(200, {})
                self.reply(404, {})
            except PermissionError:
                if len(failures)>=1024 and addr not in failures:
                    for peer in list(failures):
                        if failures[peer][-1]<=now-60:
                            del failures[peer]
                    if len(failures)>=1024:
                        return self.reply(429,{})
                failures[addr] = [t for t in failures.get(addr, []) if now-t < 60] + [now]
                with store.db:
                    store.db.execute("INSERT INTO activity(id,category,detail) VALUES(?, 'security','denied')", (uid(),))
                self.reply(403, {})
            except (OSError, sqlite3.Error):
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
    if mode in ("shop","serve","demo","private"):
        readiness.bind_profile(store.db,mode=="private")
    if mode == "private":
        if os.getenv("PAYSTACK_NGN_TEST") or os.getenv("NGN_PRICES_FILE"):
            raise ValueError("Remove disabled NGN overlays")
        api = handler(store, secrets.token_hex(32), secrets.token_hex(32), restricted=True)
        HTTPServer((os.getenv("BIND", "127.0.0.1"),8080), api).serve_forever()
    elif mode == "shop":
        from growth.web import Shop
        with Shop(8090, True, store, os.getenv("BIND", "127.0.0.1")) as shop:
            shop.serve_forever()
    elif mode == "worker":
        while True:
            if not store.tick():
                time.sleep(1)
    elif mode == "health":
        health = store.operational_health()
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
