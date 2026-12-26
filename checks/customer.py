"""Loopback private journey with synthetic verification. No provider connection."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright, expect
from cryptography.fernet import Fernet
import pyotp
import access
from integration import application
from production.demo import EXAMPLES
from production import render


def main(root):
    os.environ.update(DB=str(root/"private.db"),MFA_KEY_FILE=str(root/"mfa"))
    for key in ("PAYSTACK_USD_TEST","PAYSTACK_NGN_TEST","NGN_PRICES_FILE","TRUST_EDGE"):
        os.environ.pop(key,None)
    (root/"mfa").write_bytes(Fernet.generate_key())
    password = secrets.token_urlsafe(32)
    seed = pyotp.random_base32()
    store = application(root/"private.db")
    access.enroll(store.db,"owner","owner",password,seed)
    people = [access.enroll(store.db,name,"customer",password) for name in ("alice","bob")]
    processes = []
    url = "http://127.0.0.1:8080"
    try:
        for mode in ("private","worker"):
            processes.append(subprocess.Popen([sys.executable,"app.py",mode],env=dict(os.environ,BIND="127.0.0.1")))
        for _ in range(120):
            try:
                urlopen(url,timeout=1).close()
                break
            except OSError:
                time.sleep(.2)
        assert all(p.poll() is None for p in processes)
        expect.set_options(timeout=20000)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            admin = browser.new_page()
            admin.goto(url+"/admin")
            admin.fill("#name","owner")
            admin.fill("#token",password)
            if time.time()%30 > 26:
                time.sleep(4)
            admin.fill("#code",pyotp.TOTP(seed).now())
            admin.click("form button")
            admin.click("#policy summary")
            for _ in range(4):
                admin.once("dialog",lambda d:d.accept())
                admin.get_by_text("Enable automatic delivery",exact=True).first.click()
            expect(admin.get_by_text("Require manual approval",exact=True)).to_have_count(4)
            for i,(width,name,key) in enumerate([(375,"alice","brief-v1"),(1280,"bob","pricing-v1")]):
                page=browser.new_page(viewport=dict(width=width,height=840))
                page.set_default_timeout(15000)
                page.goto(url)
                page.fill("[name=login]",name)
                page.fill("[name=password]",password)
                page.click("#login button")
                expect(page.locator("#catalogue article")).to_have_count(4)
                expect(page.locator("#orders article")).to_have_count(0)
                offer=store.offers["service" if i==0 else "product",key]
                page.locator("#catalogue article").filter(has_text=offer["title"]).get_by_role("button",name="Choose").click()
                fields={}
                if key=="brief-v1":
                    fields=dict(EXAMPLES[key],title="Private browser rehearsal")
                    for field,value in fields.items():
                        page.fill('[name="'+field+'"]',value)
                page.once("dialog",lambda d:d.accept())
                page.click("#details button")
                expect(page.locator("#orders small")).to_have_text("pending")
                row=store.db.execute("SELECT * FROM orders WHERE customer_id=?",(people[i],)).fetchone()
                oid=row["id"]
                # The fixture bypasses transport only inside this isolated database.
                with store.db:
                    store.db.execute("INSERT INTO checkout VALUES(?, 'paystack-test','pending')",(oid,))
                receipt=dict(id="paystack-test-"+str(i+1),order_id=oid,amount=row["amount"],currency="USD",status="verified")
                assert store.record_verified(receipt,"paystack-test")
                assert not store.record_verified(receipt,"paystack-test")
                for _ in range(40):
                    if store.dashboard()[0]["status"]=="ready":
                        break
                    time.sleep(.25)
                page.click("#refresh")
                with page.expect_download() as d:
                    page.get_by_text("Download once",exact=True).click()
                assert d.value.path().read_bytes()==render.render(oid,key,fields)
                expect(page.locator("#orders small")).to_have_text("delivered")
                page.click("summary")
                page.click("#orders details button")
                expect(page.locator("#notice")).to_have_text("Support request recorded.")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.click("#exit")
                expect(page.locator("#login")).to_be_visible()
                page.close()
                print("PASS",width,key,"owned download and support",flush=True)
            browser.close()
    finally:
        store.db.close()
        for p in processes:
            p.terminate()
            p.wait(timeout=10)


with tempfile.TemporaryDirectory() as folder:
    main(Path(folder))
