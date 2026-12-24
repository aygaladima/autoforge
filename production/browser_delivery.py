"""Private synthetic check. Use a free loopback port 8090 and the pinned converter."""
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from zipfile import ZipFile

from playwright.sync_api import sync_playwright, expect

from .delivery import initialize
from .exports import ROOT, require

BASE = "http://127.0.0.1:8090"


def check(browser, width, key, choice):
    tab = browser.new_page(viewport={"width": width, "height": 850})
    tab.goto(BASE + "/offers/" + key)
    expect(tab.locator("main")).to_contain_text("One .zip file")
    require(tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Overflow")
    if choice:
        tab.select_option("select", label=choice)
    tab.click("button")
    expect(tab.locator("main")).to_contain_text(".zip")
    tab.click("form[action='/confirm'] button")
    tab.wait_for_url(BASE + "/order")
    deadline = time.monotonic() + 110
    while "ready" not in tab.inner_text("main"):
        require(time.monotonic() < deadline, "Worker timeout")
        time.sleep(.5)
        tab.reload()
    with tab.expect_download() as download, tab.expect_response(BASE + "/download") as response:
        tab.click("button")
    require(response.value.headers["content-type"] == "application/zip", "Wrong MIME")
    require(download.value.suggested_filename == "autoforge.zip", "Wrong extension")
    with ZipFile(download.value.path()) as archive:
        require(archive.testzip() is None, "Bad archive")
        original = next(name for name in archive.namelist() if ".fod" in name)
        require((choice or "Notebook").encode() in archive.read(original), "Incorrect selection")
    tab.reload()
    expect(tab.locator("main")).to_contain_text("delivered")
    tab.close()
    print(width, key, choice, "delivered", flush=True)


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        db = Path(folder) / "review.db"
        initialize(db)
        for mode in ("shop", "worker"):
            process = subprocess.Popen([sys.executable, "app.py", mode], cwd=ROOT.parent,
                                       env=dict(os.environ, DB=str(db), BIND="127.0.0.1"))
            stack.callback(stop, process)
            if mode == "shop":
                shop = process
        for _ in range(50):
            require(shop.poll() is None, "Shop startup failed")
            try:
                with urlopen(BASE + "/", timeout=2):
                    break
            except OSError:
                time.sleep(.1)
        require(shop.poll() is None, "Shop exited")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            for width in (375, 1280):
                for key, choice in [("pricing-v1", None), ("planner-v1", "EUR"),
                                    ("brief-v1", "2027-04-01"), ("billing-v1", "Invoice"),
                                    ("billing-v1", "Quotation")]:
                    check(browser, width, key, choice)
            browser.close()
