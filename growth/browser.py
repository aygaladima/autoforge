"""Optional real browser smoke. Playwright and Chromium are development tools only."""
from shutil import which

from playwright.sync_api import sync_playwright

from growth.web import Shop


def check(browser, base, width, planner):
    tab = browser.new_page(viewport=dict(width=width, height=850))
    tab.set_default_timeout(6000)
    from growth.workflow import discovery_paths
    paths = discovery_paths() if planner else ["/", "/products", "/services", "/product", "/service", "/support",
                 "/tools", "/faq", "/privacy", "/terms", "/checkout"]
    for path in paths + ["/preferences", "/support", "/checkout"]:
        assert tab.goto(base + path).ok
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
        assert tab.locator("h1").count() == 1, path
        assert tab.locator("input:not([type=hidden]),select").evaluate_all(
            "nodes => nodes.every(n => n.labels.length > 0)"), path
        if path == "/":
            tab.keyboard.press("Tab")
            assert tab.locator(".skip").evaluate("n => n === document.activeElement")
            tab.keyboard.press("Enter")
            assert tab.locator("main").evaluate("n => n === document.activeElement")
    if planner:
        tab.goto(base + "/tools")
        tab.fill('[name="cost"]', "100")
        tab.fill('[name="margin"]', "30")
        tab.click("button")
        assert "4 sales" in tab.inner_text("main")
        tab.click("main a")
        assert "Price and profit planner" in tab.inner_text("main")
        tab.click("button")
        assert "Simulated total" in tab.inner_text("main")
    tab.click("button")
    tab.wait_for_url(base + "/order")
    assert "ready" in tab.inner_text("main")
    with tab.expect_download() as download:
        tab.click("button")
    data = download.value.path().read_bytes()
    assert (b"table:formula" if planner else b"AutoForge sample guide") in data
    tab.reload()
    assert "delivered" in tab.inner_text("main")
    tab.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--production-demo", action="store_true")
    combined = parser.parse_args().production_demo
    with Shop(0, combined) as shop:

        # Keep SQLite and the server on their creating thread.
        from concurrent.futures import ThreadPoolExecutor

        def run():
            with sync_playwright() as driver:
                local = driver.chromium.launch(executable_path=which("chromium"))
                for width in (320, 375, 1280):
                    check(local, f"http://127.0.0.1:{shop.server_port}", width, combined)
                local.close()

        shop.timeout = .1
        with ThreadPoolExecutor(1) as executor:
            future = executor.submit(run)
            while not future.done():
                shop.handle_request()
            future.result()
        print("Mobile and desktop downloads passed")
