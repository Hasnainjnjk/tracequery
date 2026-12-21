"""Exercise the real browser/API integration against an already running local server."""

import argparse
import json
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


def run(url, output):
    if urlparse(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("This synthetic smoke test only targets an explicit loopback server.")
    output.mkdir(parents=True, exist_ok=True)
    for _ in range(100):
        try:
            with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=1):
                break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("The local server did not become ready.")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1536, "height": 1120}, device_scale_factor=1)
        errors, external = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: (
                external.append(request.url)
                if urlparse(request.url).hostname not in {"localhost", "127.0.0.1", "::1"}
                else None
            ),
        )
        page.goto(url, wait_until="networkidle")

        def submit_analysis():
            with page.expect_response("**/api/analyses") as event:
                page.get_by_role("button", name="Run analysis", exact=True).click()
            identifier = event.value.json()["id"]
            expect(page.locator("[data-analysis-job]")).to_have_attribute(
                "data-analysis-job", identifier
            )

        def submit_evaluation(button):
            with page.expect_response("**/api/evaluations") as event:
                page.get_by_role("button", name=button).click()
            identifier = event.value.json()["id"]
            expect(page.locator("[data-evaluation-job]")).to_have_attribute(
                "data-evaluation-job", identifier
            )

        expect(page.get_by_role("button", name="Run analysis", exact=True)).to_be_enabled()
        page.get_by_label("Business question").fill("What is net revenue by month?")
        submit_analysis()
        expect(page.get_by_text("Execution verified", exact=True)).to_be_visible(timeout=15_000)
        expect(page.locator(".bar-row")).to_have_count(6)
        page.screenshot(path=str(output / "preview.png"), full_page=True)
        page.get_by_role("button", name="SQL", exact=True).click()
        expect(page.locator(".sql-code")).to_contain_text("captured")
        page.get_by_role("button", name="Trace", exact=True).click()
        expect(page.locator(".fingerprint code")).to_have_count(2)
        page.get_by_role("button", name="Result", exact=True).click()
        with page.expect_download() as event:
            page.get_by_role("button", name="Export evidence").click()
        download = output / "download.json"
        event.value.save_as(download)
        assert json.loads(download.read_text())["result"]["verification"].startswith(
            "Execution verified"
        )

        page.get_by_label("Business question").fill("How much revenue did we make?")
        submit_analysis()
        expect(page.get_by_text("Let’s define the question.", exact=True)).to_be_visible(
            timeout=15_000
        )
        page.get_by_role("button", name="SQL editor", exact=True).click()
        page.get_by_label("SQL query").fill("DELETE FROM orders")
        submit_analysis()
        expect(page.get_by_text("This request is outside the boundary.", exact=True)).to_be_visible(
            timeout=15_000
        )

        page.get_by_role("button", name="Quality lab").click()
        submit_evaluation("Run counterexample suite")
        expect(page.locator(".score-card.candidate")).to_contain_text("36 / 36", timeout=20_000)
        page.screenshot(path=str(output / "quality-lab.png"), full_page=True)
        page.get_by_role("button", name="Details").first.click()
        expect(page.locator(".case-detail")).to_be_visible()
        page.get_by_label("Candidate metric").select_option("gross_sales")
        page.get_by_label("Candidate SQL").fill("SELECT 0")
        submit_evaluation("Validate submitted SQL")
        expect(page.locator(".score-card.candidate")).to_contain_text("1 / 4", timeout=20_000)
        page.get_by_role("button", name="Metric catalog", exact=True).click()
        expect(page.locator(".metric-card")).to_have_count(9)
        page.get_by_role("button", name="Ask this question").first.click()
        submit_analysis()
        expect(page.get_by_text("Execution verified", exact=True)).to_be_visible(timeout=15_000)

        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator(".sidebar")).not_to_be_in_viewport()
        page.screenshot(path=str(output / "mobile.png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
            "Mobile overflow"
        )
        page.get_by_role("button", name="Toggle navigation").click()
        page.get_by_role("button", name="Run history", exact=True).click()
        expect(page.get_by_role("heading", name="Nothing gets lost in the chat.")).to_be_visible()
        assert not errors, errors
        assert not external, external
        browser.close()
        print(
            "Browser passed: chart, SQL, trace, JSON export, clarification, write refusal, evaluation details, catalog, mobile navigation and overflow; no JS errors or remote requests."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, default=Path(".local/browser"))
    args = parser.parse_args()
    run(args.url, args.output)
