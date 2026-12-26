"""Disposable loopback browser matrix. No public bind, external input or outbound calls."""
from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from threading import Thread
from wsgiref.simple_server import make_server

from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright

from growth.engine import upgrade, metrics
from growth.listings import PREVIEWS
from growth.prelaunch import application


def main(folder):
    path = Path(folder) / "register.sqlite"
    key = Path(folder) / "fixture"
    key.write_bytes(Fernet.generate_key())
    os.environ.update(GROWTH_REGISTER=str(path), ACQUISITION_DATA_FILE=str(key))
    os.environ.pop("ACQUISITION_PUBLIC_ORIGIN", None)
    os.environ.pop("ACQUISITION_POLICY_FILE", None)
    with closing(sqlite3.connect(path)) as db:
        upgrade(db)
        origin = "http://127.0.0.1:8091"
        with make_server("127.0.0.1",8091,application) as server, sync_playwright() as pw:
            thread = Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
                for width in (375,1280):
                    page = browser.new_page(viewport=dict(width=width,height=850))
                    page.set_default_timeout(5000)
                    page.goto(origin)
                    page.get_by_text("Allow analytics").click()
                    for sku in PREVIEWS:
                        page.goto(origin+"/offers/"+sku)
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        for name, _ in PREVIEWS[sku]:
                            assert page.request.get(origin+"/sample/"+name).body().startswith(b"%PDF")
                    page.locator('input[name=email]').first.fill(f"test{width}@example.invalid")
                    page.locator('input[type=checkbox]').check()
                    page.get_by_text("Request updates").click()
                    token = page.locator("code").inner_text()
                    page.goto(origin+"/withdraw")
                    page.fill("input[name=token]",token)
                    page.locator("button").click()
                    page.goto(origin+"/margin")
                    page.fill("input[name=cost]","400")
                    page.fill("input[name=margin]","20")
                    page.locator("button").click()
                    assert "5.00" in page.inner_text("main")
                    page.close()
                browser.close()
            finally:
                server.shutdown()
                thread.join()
        result = metrics(db,0,2**40)
        assert not result["public"] and len(result["synthetic"])==9
        assert all(row["viewing_browsers"]==row["previews"]==2 for row in result["synthetic"].values())
        assert db.execute("SELECT count(*) FROM contacts WHERE state='suppressed'").fetchone()[0]==2
        print("PASS synthetic only · 18 pages · 26 sample requests · two withdrawals · two calculations")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        main(temp)
