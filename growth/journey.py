"""Optional local Chromium check with a real worker and a disposable database."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

from growth.monitor import report
from growth.positioning import PITCH
from growth.listings import PREVIEWS
from growth.desk import USD
from growth.web import Shop
from integration import application


def exercise(port):
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
        for width in (320, 375, 1280):
            tab = browser.new_page(viewport=dict(width=width, height=850))
            tab.set_default_timeout(8000)
            tab.goto(f"http://127.0.0.1:{port}/")

            def check():
                assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), tab.url
                assert tab.locator("h1").count() == 1

            tab.keyboard.press("Tab")
            assert tab.locator(".skip").evaluate("el => el === document.activeElement")
            tab.keyboard.press("Enter")
            assert tab.evaluate("document.activeElement.id") == "content"
            for key, cents in USD.items():
                tab.goto(f"http://127.0.0.1:{port}/offers/{key}")
                check()
                assert PITCH[key][0] in tab.title()
                assert f"USD {cents/100:.2f}" in tab.inner_text(".quote")
                tab.click(".scope summary")
                assert PITCH[key][3] in tab.inner_text(".scope")
                assert tab.locator(".sample a").count() == len(PREVIEWS[key])
                check()
            for link in ("nav a[href='/learn']", "main a[href='/learn/quotation-or-invoice']",
                         "main a[href^='/offers/billing-v1']"):
                tab.click(link)
                check()
            with tab.expect_download() as preview:
                tab.click("a[href='/samples/invoice.pdf']")
            assert preview.value.path().read_bytes().startswith(b"%PDF-")
            tab.select_option("select", label="Invoice")
            tab.click("button")
            check()
            assert "USD 6.00" in tab.inner_text("main")
            tab.click("form[action='/confirm'] button")
            tab.wait_for_url(f"http://127.0.0.1:{port}/order")
            for _ in range(15):
                if "ready" in tab.inner_text("main"):
                    break
                time.sleep(.4)
                tab.reload()
            check()
            with tab.expect_download() as download:
                tab.click("button")
            data = download.value.path().read_bytes()
            assert download.value.suggested_filename.endswith(".fodt")
            assert all(marker in data for marker in (b"Invoice", b"I-017", b"USD 153.00"))
            tab.reload()
            assert "delivered" in tab.inner_text("main")
            tab.click("main a[href='/support']")
            tab.select_option("select", label="Billing totals")
            tab.click("button")
            assert "manually" in tab.inner_text("main")
            tab.click("main a[href='/support']")
            tab.select_option("select", label="Download failure")
            tab.click("button")
            check()
            assert "Demo reference" in tab.inner_text("main")
            tab.close()
            print(width, "discovery, sample, receipt, delivery and support passed", flush=True)
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "journey.db")
        with Shop(0, True, application(path)) as shop, ThreadPoolExecutor(1) as pool:
            worker = subprocess.Popen([sys.executable, "app.py", "worker"], env=dict(os.environ, DB=path))
            try:
                shop.timeout = .1
                future = pool.submit(exercise, shop.server_port)
                while not future.done():
                    shop.handle_request()
                future.result()
                stats = report(shop.store.db)
                assert dict(action="preview", offer="billing-v1", count=3) in stats["events"]
                assert stats["channels"] == [dict(offer="billing-v1", source="guide", attempts=3,
                                                  linked_receipts=3)]
                assert stats["receipts"] == [dict(offer="billing-v1", currency="USD", source="guide",
                                                  receipts=3, minor_units=1800, delivered=3)]
                assert shop.store.db.execute("SELECT count(*) FROM activity WHERE category='support'").fetchone()[0] == 3
            finally:
                worker.terminate()
                worker.wait(timeout=10)
