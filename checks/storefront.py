"""Run against disposable Compose data with API, shop and worker running."""
import os
import shutil
import time

from playwright.sync_api import sync_playwright, expect

base = "http://127.0.0.1:8090"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in (375, 1280):
        for key, choice, marker in [
            ("pricing-v1", None, b"Notebook"), ("planner-v1", "GBP", b"GBP"),
            ("billing-v1", "Invoice", b"Invoice"), ("brief-v1", "2027-04-01", b"2027-04-01")
        ]:
            tab = browser.new_page(viewport={"width": width, "height": 850})
            tab.set_default_timeout(12000)
            tab.goto(base+"/offers/"+key)
            assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if choice:
                tab.select_option("select", label=choice)
            tab.click("button")
            tab.click("form[action='/confirm'] button")
            tab.wait_for_url(base+"/order")
            for _ in range(20):
                if "ready" in tab.inner_text("main"):
                    break
                time.sleep(.5)
                tab.reload()
            assert tab.request.get(base+"/guide").ok
            with tab.expect_download() as response:
                tab.click("button")
            assert marker in response.value.path().read_bytes()
            tab.reload()
            expect(tab.locator("main")).to_contain_text("delivered")
            tab.close()
            print(width, key, "delivered", flush=True)
        page = browser.new_page(viewport={"width":width,"height":850})
        page.goto("http://127.0.0.1:8080/admin")
        page.fill("#token", os.environ["ADMIN"])
        page.click("form button")
        expect(page.locator("#panel")).to_be_visible()
        for name in ("Catalogue","Production jobs","Reconciliation","Audit","Marketing","Artifacts"):
            page.select_option("#view", label=name)
            expect(page.locator("#records table")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        page.click("#exit")
        expect(page.locator("#login")).to_be_visible()
        page.close()
