"""Disposable customer studio matrix. Run from the root after building the worker."""
import argparse
from contextlib import ExitStack, closing
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

import access
import artifacts
from growth.fixture import transport
from growth.listings import PREVIEWS, SAMPLES_BY_NAME
from growth.monitor import studio_traffic
from integration import application
import payments
from production import render
from production.portfolio import INDEX, PRODUCTS, verify
from production.demo import EXAMPLES


def variants():
    for (_, key), offer in INDEX.items():
        fields = EXAMPLES.get(key, {})
        yield key, offer, fields
        if key == "billing-v1":
            yield key, offer, dict(fields, type="Invoice", reference="I-017")


def submit(page, key, offer, fields, fmt, formats):
    card = page.locator("#offer-" + key)
    expect(card.locator("h3")).to_have_text(offer["title"])
    expect(card).to_contain_text(f"USD {offer['amount']/100:.2f}")
    if not card.locator("details").evaluate("el => el.open"):
        card.locator("summary").click()
    expect(card.locator("details p").first).to_be_visible()
    for i, (slug, _) in enumerate(PREVIEWS[key]):
        with page.expect_download() as result:
            card.locator("details button").nth(i).click()
        assert result.value.path().read_bytes() == SAMPLES_BY_NAME[slug].read_bytes()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    card.get_by_role("button", name="Choose").click()
    form = page.locator("#details")
    assert form.locator("[name=format] option").all_text_contents() == formats
    form.locator("[name=format]").select_option(fmt)
    for name, value in fields.items():
        if name == "items":
            for i, item in enumerate(value, 1):
                form.locator(f"[name=item{i}]").fill(item)
        else:
            control = form.locator(f"[name={name}]")
            if control.evaluate("e => e.tagName") == "SELECT":
                control.select_option(value)
            else:
                control.fill(str(value))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    dialogs = []
    def confirm(dialog):
        dialogs.append(dialog.message)
        dialog.accept()
    page.once("dialog", confirm)
    form.locator("button").click()
    expect(form).to_be_hidden()
    assert fmt.upper() in dialogs[0] and f"{offer['amount']/100:.2f}" in dialogs[0]


def journey(browser, store, user, password, width, full, index):
    key, offer, fields = list(variants())[index]
    page = browser.new_page(viewport=dict(width=width, height=850))
    page.goto("http://127.0.0.1:8080/")
    page.fill("[name=login]", user)
    page.fill("[name=password]", password)
    page.click("#login button")
    expect(page.locator("#catalogue article")).to_have_count(9)
    expect(page.locator("#orders article")).to_have_count(0)
    formats = (["fods", "xlsx"] if key in ("pricing-v1", "planner-v1") else ["fodt", "docx"]) + ["pdf", "zip"]
    if key in PRODUCTS:
        formats = ["zip"]
    secret = "sk_test_" + secrets.token_hex(24)
    for fmt in formats if full else formats[:1]:
        submit(page, key, offer, fields, fmt, formats)
        row = store.db.execute("SELECT * FROM orders ORDER BY rowid DESC LIMIT 1").fetchone()
        oid = row["id"]
        card = page.locator("#orders article").filter(has_text=oid)
        expect(card).to_contain_text("Payment testing is disabled.")
        expect(card).to_contain_text(" · " + fmt + " · ")
        assert row["amount"] == offer["amount"] and row["currency"] == "USD"
        payments.initialize(store, oid, row["customer_id"], "fixture@example.invalid", secret, transport=transport)
        assert payments.verify_reference(store, oid, secret, transport=transport)
        assert not payments.verify_reference(store, oid, secret, transport=transport)
        deadline = time.monotonic() + 330
        while time.monotonic() < deadline:
            status = store.db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
            if status in ("ready", "exception"):
                break
            time.sleep(.3)
        assert status == "ready", (key, fmt, status)
        page.click("#refresh")
        with page.expect_download() as result:
            card.get_by_text("Download once", exact=True).click()
        data = result.value.path().read_bytes()
        assert result.value.suggested_filename == f"autoforge-{oid}.{fmt}"
        assert artifacts.validate(fmt, data) == store.db.execute(
            "SELECT sha FROM artifacts WHERE oid=? AND ext=?", (oid, fmt)).fetchone()[0]
        if key in PRODUCTS:
            verify(key, data)
        elif fmt == formats[0]:
            assert data == render.render(oid, key, fields)
        expect(card.locator("small")).to_have_text("delivered")
        card.locator("summary").click()
        card.locator("[name=topic]").select_option("Download failure")
        card.locator("details button").click()
        expect(page.locator("#notice")).to_have_text("Support request recorded.")
        assert store.db.execute("SELECT count(*) FROM tickets WHERE oid=?", (oid,)).fetchone()[0] == 1
        print("PASS", width, key, fields.get("type", ""), fmt, flush=True)
    traffic = studio_traffic(store.db)
    assert traffic["catalogue"] and traffic[PREVIEWS[key][0][0]]
    page.click("#exit")
    expect(page.locator("#login")).to_be_visible()
    page.close()


def main(full):
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        db = Path(folder) / "orders.db"
        env = dict(os.environ, DB=str(db), BIND="127.0.0.1")
        for key in ("PAYSTACK_USD_TEST", "PAYSTACK_NGN_TEST", "TRUST_EDGE", "NGN_PRICES_FILE"):
            env.pop(key, None)
        os.environ.pop("NGN_PRICES_FILE", None)
        store = application(db)
        stack.enter_context(closing(store.db))
        password = secrets.token_urlsafe(32)
        for i, (key, _, _) in enumerate(variants()):
            access.enroll(store.db, f"buyer{i}", "customer", password)
            access.enroll(store.db, f"wide{i}", "customer", password)
            access.control(store.db, dict(role="owner", id="fixture"), "offer." + key, True)
            access.control(store.db, dict(role="owner", id="fixture"), "auto." + key, True)
        api = stack.enter_context(subprocess.Popen([sys.executable, "app.py", "private"], env=env))
        stack.callback(api.terminate)
        for _ in range(80):
            try:
                with urlopen("http://127.0.0.1:8080/", timeout=1):
                    break
            except OSError:
                time.sleep(.15)
        assert api.poll() is None
        if full:
            name = "accept-" + secrets.token_hex(8)
            subprocess.run(["docker", "run", "--rm", "-d", "--pull=never", "--name", name,
                            "--network", "none", "--read-only", "--tmpfs", "/tmp:rw,size=256m",
                            "--cap-drop", "ALL", "--user", f"{os.getuid()}:{os.getgid()}",
                            "-v", folder + ":/data", "-e", "DB=/data/orders.db",
                            "autoforge-worker:local"], check=True)
            stack.callback(subprocess.run, ["docker", "stop", name], check=True)
        else:
            worker = stack.enter_context(subprocess.Popen([sys.executable, "app.py", "worker"], env=env))
            stack.callback(worker.terminate)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        stack.callback(browser.close)
        for i, _ in enumerate(variants()):
            journey(browser, store, f"buyer{i}", password, 375, full, i)
            journey(browser, store, f"wide{i}", password, 1280, full, i)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--all-formats", action="store_true")
    main(parser.parse_args().all_formats)
