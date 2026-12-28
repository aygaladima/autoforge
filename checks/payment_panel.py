"""Check the owner-only controls on loopback with no provider credentials or transport."""
from concurrent.futures import ThreadPoolExecutor
from http.server import HTTPServer
import os
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
from unittest.mock import patch

from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright, expect
import pyotp

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import access
from app import handler
from integration import application
import settlement


def exercise():
    with tempfile.TemporaryDirectory() as temp:
        key = Path(temp)/"fixture.key"
        key.write_bytes(Fernet.generate_key())
        with patch.dict(os.environ,MFA_KEY_FILE=str(key), PAYSTACK_USD_TEST="",
                        PAYSTACK_NGN_TEST="",NGN_PRICES_FILE="",TRUST_EDGE=""):
            store = application(":memory:")
            password = secrets.token_urlsafe(24)
            for role in ("owner","operator"):
                seed = pyotp.random_base32()
                access.enroll(store.db,role,role,password,seed)
                if role=="owner":
                    owner_seed=seed
            settlement.notice(store,dict(event="charge.dispute.create",data=dict(transaction=11)))
            api = handler(store,secrets.token_hex(32),secrets.token_hex(32),restricted=True)
            with HTTPServer(("127.0.0.1",0),api) as server, ThreadPoolExecutor(1) as pool:
                server.timeout=0.1
                future=pool.submit(browser,server.server_port,password,owner_seed,seed)
                while not future.done():
                    server.handle_request()
                future.result()
            assert store.paused()
            assert store.db.execute("SELECT outcome FROM payment_cases").fetchone()[0]=="unrelated"
            store.db.close()


def browser(port,password,owner_seed,staff_seed):
    with sync_playwright() as pw:
        app = pw.chromium.launch(executable_path=shutil.which("chromium"))
        for role,seed,width in (("owner",owner_seed,375),("operator",staff_seed,1280)):
            page=app.new_page(viewport=dict(width=width,height=820))
            page.set_default_timeout(10000)
            page.goto(f"http://127.0.0.1:{port}/admin")
            page.fill("#name",role)
            page.fill("#token",password)
            page.fill("#code",pyotp.TOTP(seed).now())
            page.click("#login button")
            expect(page.locator("#panel")).to_be_visible()
            if role=="owner":
                page.click("#hosting summary")
                expect(page.locator("#hostingFacts")).to_contain_text("Unknown")
                expect(page.locator("#stopHost")).to_be_hidden()
                page.click("#payments summary")
                expect(page.locator("#paymentStatus")).to_contain_text("Disabled")
                expect(page.locator("#windowButton")).to_be_disabled()
                replies=iter(["","unrelated",None])
                page.on("dialog",lambda d:d.accept(next(replies)))
                page.click("#cases button")
                expect(page.locator("#cases button")).to_have_count(0)
            else:
                expect(page.locator("#hosting")).to_be_hidden()
                expect(page.locator("#payments")).to_be_hidden()
            page.close()
        app.close()


if __name__=="__main__":
    exercise()
    print("PASS owner case review, disabled checkout and operator isolation")
