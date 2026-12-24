"""Private disposable storefront. Run with python -m growth.web."""
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from sqlite3 import Error
from urllib.parse import parse_qsl

from core import Store, uid
from growth.adapter import growth, sample
from growth.consent import Preferences
from growth.discovery import GUIDES, catalogue, learn
from growth.support import REQUIREMENTS, enquire
from growth.views import page, render, service_confirmation
from growth.listings import COPY, Listings


class Shop(HTTPServer):
    def __init__(self, port=8090, production_demo=False):
        super().__init__(("127.0.0.1", port), Handler)
        self.listings = Listings() if production_demo else None
        self.store = self.listings.store if self.listings else Store(":memory:", growth=growth)
        self.growth = self.listings.tracker if self.listings else sample()
        self.sessions = {}
        self.queue = []

    def service_actions(self):
        # HTTPServer invokes this on the SQLite owner's thread while serving.
        # Core owns job eligibility, backoff and the retry limit.
        if self.store.health()["queue"]:
            self.store.tick()

    def server_close(self):
        super().server_close()
        if hasattr(self, "store"):
            self.store.db.close()

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(0.5)
        return sock, address


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body="", mime="text/html; charset=utf-8", location=None, ext="txt"):
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; "
                         "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Type", mime)
        if location:
            self.send_header("Location", location)
        if getattr(self, "new", False):
            self.send_header("Set-Cookie", f"demo={self.sid}; HttpOnly; SameSite=Strict; Path=/")
        if isinstance(body, bytes):
            self.send_header("Content-Disposition", f'attachment; filename="autoforge.{ext}"')
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else body.encode())

    def dispatch(self):
        shop = self.server
        host = f"127.0.0.1:{shop.server_port}"
        if self.headers.get_all("Host") != [host]:
            return self.reply(403)
        if self.command == "GET" and self.path == "/style.css":
            return self.reply(200, Path(__file__).with_name("style.css").read_text(), "text/css")
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("demo")
        except CookieError:
            return self.reply(400)
        self.sid = cookie.value if cookie else None
        self.new = self.sid not in shop.sessions
        if self.new:
            if self.command != "GET":
                return self.reply(403)
            if len(shop.sessions) >= 100:
                return self.reply(429)
            self.sid = uid()
            shop.sessions[self.sid] = dict(token=uid(), order=None, sources={}, requests=0, brief=None, preferences=Preferences())
        session = shop.sessions[self.sid]
        session["requests"] += 1
        if session["requests"] > 200:
            return self.reply(429)
        try:
            if self.command == "POST":
                return self.submit(session)
            if self.path == "/preferences":
                return self.reply(200, session["preferences"].render(session["token"]))
            if self.path == "/learn" or self.path in GUIDES:
                return self.reply(200, learn(self.path, bool(shop.listings)))
            route, _, query = self.path.partition("?")
            source = {"from=calculator": "calculator", "from=guide": "guide"}.get(query, "direct")
            if source != "direct" and (route == "/product" or route.startswith("/offers/")):
                self.path = route
            if self.path in ("/", "/product", "/service"):
                service = self.path == "/service"
                key = "s1" if service else "p1"
                if self.path == "/" and shop.listings:
                    key = "pricing-v1"
                if self.path != "/":
                    session["sources"][key] = source
                shop.growth.record(uid(), "visit" if self.path == "/" else "view",
                                   "service" if service else "product", key, source)
            if shop.listings and self.path in ("/", "/products", "/services"):
                return self.reply(200, catalogue(self.path, shop.listings))
            if shop.listings and self.path == "/guide":
                import production
                guide = Path(production.__file__).with_name("GUIDE.md")
                return self.reply(200, guide.read_text(encoding="utf-8"), "text/plain; charset=utf-8")
            if shop.listings and self.path.startswith("/offers/"):
                key = self.path.removeprefix("/offers/")
                kind, _ = shop.listings.rows[key]
                session["sources"][key] = source
                shop.growth.record(uid(), "view", kind, key, source)
                return self.reply(200, shop.listings.detail(key, session["token"]))
            order = next((r for r in shop.store.dashboard() if r["id"] == session["order"]), None)
            if order:
                order["title"] = shop.store.offers[order["kind"], order["offer_id"]]["title"]
            body = render(self.path, session["token"], order)
            if shop.listings:
                if self.path == "/order" and order and order["offer_id"] in COPY:
                    body = body.replace("</main>", '<p><a href="/guide">Open the customer guide →</a></p></main>')
                elif self.path == "/tools":
                    body = body.replace("</main>", '<a href="/offers/pricing-v1?from=calculator">Compare item margins →</a></main>')
            return self.reply(200, body)
        except LookupError:
            return self.reply(404, page("Missing", "<h1>Page unavailable</h1>"))
        except (ValueError, Error, PermissionError):
            return self.reply(400, page("Unavailable", '<h1>Request unavailable</h1>'
                              '<p>Check My order before trying again. Contact the local operator if needed.</p>'))

    def submit(self, session):
        shop = self.server
        if ("Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length", [])) != 1
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"
                or self.headers.get("Origin", "http://" + self.headers["Host"]) != "http://" + self.headers["Host"]):
            return self.reply(403)
        size = int(self.headers["Content-Length"])
        if not 0 < size <= 1024:
            raise ValueError
        pairs = parse_qsl(self.rfile.read(size).decode("ascii"), strict_parsing=True,
                          keep_blank_values=True, max_num_fields=3)
        data = dict(pairs)
        submitted = data.pop("token", "")
        if len(data) + 1 != len(pairs) or submitted != session["token"]:
            return self.reply(403, page("Form expired", "<h1>Reload this form</h1>"
                              '<p>Check <a href="/order">My order</a> before submitting again.</p>'))
        session["token"] = uid()
        if self.path == "/preferences" and set(data) == {"choice"}:
            session["preferences"].change(data["choice"])
            return self.reply(303, location="/preferences")
        if shop.listings and self.path.startswith("/offers/"):
            key = self.path.removeprefix("/offers/")
            if key not in shop.listings.rows or session["order"]:
                raise ValueError
            body = shop.listings.review(key, data, session["token"])
            session["selection"] = (key, data, session["sources"].get(key, "direct"), session["token"])
            return self.reply(200, body)
        if shop.listings and self.path == "/confirm" and not data and not session["order"]:
            selection = session.pop("selection", None)
            if selection is None or selection[3] != submitted:
                raise ValueError
            session["order"] = shop.listings.order(*selection[:3])
            return self.fulfil()
        if self.path == "/checkout" and data in ({"offer": "p1"}, {"offer": "s1"}):
            service = data["offer"] == "s1"
            if service and not session["brief"]:
                raise ValueError
            if session["order"] is None:
                session["order"] = shop.growth.checkout(
                    shop.store, "service" if service else "product", data["offer"],
                    session["sources"].get(data["offer"], "direct"))
                if service:
                    session["brief"]["order_id"] = session["order"]
                return self.fulfil()
            elif not any(r["id"] == session["order"] and r["offer_id"] == data["offer"]
                         for r in shop.store.dashboard()):
                raise ValueError
            return self.reply(303, location="/order")
        if self.path == "/download" and not data and session["order"]:
            oid = session["order"]
            key = next(row["offer_id"] for row in shop.store.dashboard() if row["id"] == oid)
            ext = COPY[key][0] if key in COPY else "txt"
            return self.reply(200, shop.store.download(oid, shop.store.approve(oid)),
                              "application/octet-stream", ext=ext)
        if ((self.path == "/service" and set(data) == {"material", "topic"}
             and data["topic"] in REQUIREMENTS) or
                (self.path == "/support" and set(data) == {"topic"})):
            context = next(((r["kind"], r["offer_id"]) for r in shop.store.dashboard()
                            if r["id"] == session["order"]), None)
            answer = enquire(shop.growth, shop.queue, context=context, **data)
            if self.path == "/service":
                session["brief"] = shop.queue[-1]
                return self.reply(200, service_confirmation(answer, session["token"]))
            return self.reply(200, page("Support", f"<h1>Support</h1><p>{answer}</p>"))
        if self.path == "/tools" and set(data) == {"cost", "margin"}:
            cost, margin = int(data["cost"]), int(data["margin"])
            if 1 <= cost <= 99999999 and 1 <= margin <= 99999999:
                units = (cost + margin - 1) // margin
                target = "/offers/pricing-v1" if shop.listings else "/product"
                return self.reply(200, page("Estimate", f"<h1>{units} sales to break even</h1>"
                    '<p>Estimate only. Assumes constant costs and contribution.</p>'
                    f'<a href="{target}?from=calculator">Explore a digital product checkout →</a>'))
        raise ValueError

    def fulfil(self):
        self.server.store.tick()
        return self.reply(303, location="/order")

    do_GET = do_POST = dispatch


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--production-demo", action="store_true", help="Include reviewed templates (default)")
    modes.add_argument("--fixtures-only", action="store_true", help="Original Guide and Review only")
    with Shop(production_demo=not parser.parse_args().fixtures_only) as server:
        print("Private demo at http://127.0.0.1:8090")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print(server.growth.report(server.store))
            print("Review queue", server.queue)
            print("Demo tip opt-ins", sum(s["preferences"].allowed for s in server.sessions.values()))
