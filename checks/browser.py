"""Optional local smoke test. Requires Playwright and Chromium."""
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    env = dict(os.environ, DB=str(Path(tmp)/"demo.db"), ADMIN=secrets.token_hex(),
               PROVIDER=secrets.token_hex(), VIEWER=secrets.token_hex())
    processes = []
    def start(mode):
        processes.append(subprocess.Popen([sys.executable, "app.py", mode], env=env))
    try:
        start("serve")
        url = "http://127.0.0.1:8080/admin"
        for _ in range(80):
            try:
                urlopen(url, timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        assert processes[0].poll() is None
        start("worker")
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.set_default_timeout(15000)
        page.goto(url)
        for role in ("VIEWER", "ADMIN"):
            page.fill("#token", env[role])
            page.click("form button")
            expect(page.locator("#panel")).to_be_visible()
            if role == "VIEWER":
                expect(page.locator("#create")).to_be_hidden()
                assert page.request.post(url[:-5]+"simulate", headers={"Authorization":"Bearer "+env[role]}).status == 403
                page.click("#exit")
        page.select_option("#offers", index=1)
        page.click("#create")
        page.get_by_text("Approve", exact=True).click()
        expect(page.locator("#result")).to_have_value(__import__("re").compile(".{32,}"))
        page.set_viewport_size({"width":375,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click("#exit")
        expect(page.locator("#login")).to_be_visible()
        print("Browser checks passed")
    finally:
        for proc in processes:
            proc.terminate()
            proc.wait()
