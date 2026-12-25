"""Browser fixture, failure screenshots and the HTML report shown in Jenkins."""
import html
import os
import shutil
import time
from pathlib import Path

import pytest
import requests
from selenium import webdriver

BASE_URL = os.environ["BASE_URL"]
SELENIUM_URL = os.environ["SELENIUM_URL"]
REPORTS = Path("reports")
RESULTS = []


def wait_for(url, seconds=90):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if requests.get(url, timeout=3).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    pytest.exit(f"{url} was not ready after {seconds} seconds", returncode=3)


@pytest.fixture(scope="session")
def browser():
    wait_for(f"{BASE_URL}/orders")
    wait_for(BASE_URL)
    wait_for(f"{SELENIUM_URL}/status")
    options = webdriver.ChromeOptions()
    options.add_argument("--window-size=1280,900")
    driver = webdriver.Remote(SELENIUM_URL, options=options)
    yield driver
    driver.quit()


@pytest.fixture
def store(browser):
    browser.get(BASE_URL)
    return browser


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call" or report.failed:
        screenshot = ""
        driver = item.funcargs.get("browser")
        if report.failed and driver:
            screenshot = f"{item.name}.png"
            REPORTS.mkdir(exist_ok=True)
            driver.save_screenshot(str(REPORTS / screenshot))
        RESULTS.append((item.name, report.outcome, report.duration, report.longreprtext, screenshot))
    return report


def pytest_sessionfinish():
    # Plain HTML with a separate stylesheet, so Jenkins' default security policy can show it.
    rows = "".join(
        f"<tr><td>{html.escape(name)}</td><td class='{outcome}'>{outcome}</td><td>{seconds:.2f} s</td>"
        f"<td><pre>{html.escape(error[-1500:])}</pre>"
        + (f"<img src='{shot}' alt='Screenshot of the failure'>" if shot else "") + "</td></tr>"
        for name, outcome, seconds, error, shot in RESULTS)
    passed = sum(outcome == "passed" for _, outcome, *_ in RESULTS)
    REPORTS.mkdir(exist_ok=True)
    shutil.copy("report.css", REPORTS)
    (REPORTS / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Functional tests</title>"
        "<link rel='stylesheet' href='report.css'><h1>Functional tests</h1>"
        f"<p>{passed} of {len(RESULTS)} passed</p><table><tr><th>Test</th><th>Result</th>"
        f"<th>Time</th><th>Details</th></tr>{rows}</table>", encoding="utf-8")
