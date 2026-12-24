"""Loopback browser integration. Real restricted handler, synthetic payment transport."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import HTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect

import access
from app import handler
from growth.private import build
from integration import application
import payments


CASES = [
    ("billing-v1", "Invoice", b"I-017"),
    ("pricing-v1", None, b"Notebook"),
    ("planner-v1", "GBP", b"GBP"),
    ("brief-v1", "2027-04-01", b"2027-04-01"),
]


def browser_run(url, password, path, secret):
    with sync_playwright() as pw, closing(application(path).db) as db:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        for width, key, choice, marker in [(w, *case) for w in (320, 1280) for case in CASES]:
            tab = browser.new_page(viewport=dict(width=width, height=850))
            tab.set_default_timeout(5000)
            tab.goto(url + "/store")
            tab.fill('[name="login"]', key + str(width))
            tab.fill('[name="password"]', password)
            tab.click("#login button")
            expect(tab.locator("#message")).to_have_text("No orders yet.")
            tab.select_option("#offer", key)
            if choice:
                tab.select_option("#option", label=choice)
            tab.click("#selectOffer button")
            assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
            tab.click("#confirm")
            tab.get_by_text("Rehearse checkout").click()
            expect(tab.locator("#message")).to_contain_text("initialized")
            oid = db.execute("SELECT oid FROM checkout ORDER BY rowid DESC").fetchone()[0]
            store = application(path)
            try:
                assert payments.verify_reference(store, oid, secret, transport=transport)
                for _ in range(60):
                    if db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0] == "ready":
                        break
                    time.sleep(.15)
                grant = store.approve(oid)
            finally:
                store.db.close()
            tab.click("#refresh")
            tab.fill("#orders input", grant)
            assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with tab.expect_download() as result:
                tab.get_by_text("Download once").click()
            assert marker in result.value.path().read_bytes()
            assert result.value.suggested_filename.endswith(".fods" if key in ("planner-v1", "pricing-v1") else ".fodt")
            replay = tab.evaluate("""async ([id, grant]) => {
                const r = await fetch('/download/' + id, {headers: {Authorization: 'Bearer ' + session,
                    'X-Grant': grant}});
                return r.status;
            }""", [oid, grant])
            assert replay == 403
            expect(tab.locator("#orders")).to_contain_text("delivered")
            tab.get_by_text("Request support").click()
            expect(tab.locator("#message")).to_contain_text("Reference")
            tab.click("#logout")
            expect(tab.locator("#message")).to_have_text("Signed out.")
            tab.close()
            print(width, key, "restricted journey passed")
        browser.close()
        assert db.execute("SELECT count(*) FROM tickets").fetchone()[0] == 2 * len(CASES)
        assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0


receipts = {}


def transport(req, timeout):
    if req.data:
        order = json.loads(req.data)
        oid = order["reference"]
        assert oid not in receipts and order["email"] == "fixture@example.invalid"
        receipts[oid] = dict(order, id=len(receipts)+1, domain="test", status="success")
        data = dict(reference=oid, authorization_url="https://checkout.paystack.com/fixture")
    else:
        data = receipts[req.full_url.split("/")[-1]]
    response = BytesIO(json.dumps(dict(status=True, data=data)).encode())
    response.status = 200
    return response


def run(folder):
    path = str(folder / "private.db")
    assets = folder / "assets"
    build(assets)
    password = secrets.token_urlsafe(32)
    secret = "sk_test_" + secrets.token_hex(24)
    store = application(path)
    for width in (320, 1280):
        for key, _, _ in CASES:
            access.enroll(store.db, key + str(width), "customer", password)

    with patch.dict(os.environ, PAYSTACK_USD_TEST="confirmed"):
        base = handler(store, secrets.token_hex(32), secrets.token_hex(32), restricted=True, paystack=secret)

    class Edge(base):
        def do_GET(self):
            files = {"/store": ("html", "text/html"), "/store.js": ("js", "application/javascript"),
                     "/store.css": ("css", "text/css")}
            if self.path not in files:
                return super().do_GET()
            ext, mime = files[self.path]
            data = (assets / ("customer." + ext)).read_bytes()
            data = data.replace(b"const localFixture = false;", b"const localFixture = true;")
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Edge) as server, ThreadPoolExecutor(1) as pool, \
            patch.dict(os.environ, TRUST_EDGE="1"), patch("urllib.request.build_opener") as opener:
        opener.return_value.open = transport
        server.timeout = .1
        worker = subprocess.Popen([sys.executable, "app.py", "worker"], env=dict(os.environ, DB=path))
        try:
            future = pool.submit(browser_run, f"http://127.0.0.1:{server.server_port}", password, path, secret)
            while not future.done():
                server.handle_request()
            future.result()
        finally:
            worker.terminate()
            worker.wait(timeout=10)
            store.db.close()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        run(Path(directory))
