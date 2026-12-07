"""Run against npm run start, after a successful npm run build."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8766/"

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors, external = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: external.append(request.url) if not request.url.startswith(URL) else None)
        page.goto(URL)
        scenario = page.get_by_label("Scenario")
        mode = page.get_by_label("Presentation")
        for selected in ("disabled", "generated"):
            mode.select_option(selected)
            expect(page.get_by_role("heading", name="Research plan")).to_be_visible()
            if selected == "generated":
                expect(page.get_by_text("Official renderer candidate", exact=True)).to_be_visible()
            page.get_by_label("Candidate limit").select_option("2")
            page.get_by_label("Confirm this draft only").focus()
            page.keyboard.press("Space")
            page.get_by_role("button", name="Confirm draft").press("Enter")
            expect(page.get_by_text("Draft confirmed. No research started.")).to_be_visible()
            page.screenshot(path=str(ROOT / f"plan-{selected}.png"), full_page=True)
            scenario.select_option("compare")
            expect(page.get_by_role("heading", name="Lead comparison")).to_be_visible()
            if selected == "generated":
                expect(page.get_by_text("Official renderer candidate", exact=True)).to_be_visible()
            expect(page.get_by_text("Aster Forge (fictional)", exact=True)).to_be_visible()
            expect(page.get_by_text("E-04 · Fixture access denied;", exact=False)).to_be_visible()
            page.screenshot(path=str(ROOT / f"compare-{selected}.png"), full_page=True)
            scenario.select_option("plan")
        for fault in ("invalid", "unsupported", "interrupted", "generation-failed", "stale", "assistant-unavailable"):
            mode.select_option(fault)
            expect(page.get_by_text("Conventional fallback:", exact=False)).to_be_visible()
            expect(page.get_by_role("heading", name="Research plan")).to_be_visible()
        scenario.select_option("compare")
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.get_by_role("heading", name="Lead comparison")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(ROOT / "fallback-mobile.png"), full_page=True)
        assert not errors, errors
        assert not external, external
        print("PASS: scripted static/generated workflows, fallback modes, keyboard confirmation, narrow layout, no external requests/page errors")
        browser.close()

if __name__ == "__main__":
    main()
