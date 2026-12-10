import json
import os
import re
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Playwright, sync_playwright

SITE_URL = os.environ.get("PLAYDATE_SITE_URL", "").rstrip("/")

ApiCall = Callable[..., tuple[int, Any]]


def iso(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(scope="session")
def api_url() -> str:
    with urllib.request.urlopen(f"{SITE_URL}/config.js") as resp:
        return re.search(r'"(https://[^"]+)"', resp.read().decode()).group(1)


@pytest.fixture(scope="session")
def api(api_url: str) -> ApiCall:
    def call(method: str, path: str, user: str = "admin", body: Any = None) -> tuple[int, Any]:
        req = urllib.request.Request(
            api_url + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", "X-User-Id": user},
        )
        try:
            with urllib.request.urlopen(req) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        return status, json.loads(raw) if raw else None

    return call


@pytest.fixture(scope="session")
def playwright_instance() -> Iterator[Playwright]:
    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def browser(playwright_instance: Playwright) -> Iterator[Browser]:
    browser = playwright_instance.chromium.launch()
    yield browser
    browser.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context()
    page = context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(SITE_URL)
    page.wait_for_selector("#view h1")
    yield page
    context.close()


@pytest.fixture
def make_event(api: ApiCall) -> Iterator[Callable[..., dict[str, Any]]]:
    created: list[str] = []

    def make(days: int = 30, title: str | None = None) -> dict[str, Any]:
        body = {
            "title": title or f"UI test {uuid.uuid4().hex[:8]}",
            "location": "Test Park",
            "startsAt": iso(days),
        }
        status, event = api("POST", "/events", "admin", body)
        assert status == 201
        created.append(event["id"])
        return event

    yield make
    for event_id in created:
        api("DELETE", f"/events/{event_id}", "admin")


def act_as(page: Page, user_id: str) -> None:
    with page.expect_response(lambda r: r.url.endswith("/users/me")):
        page.select_option("#user-select", user_id)
    page.wait_for_timeout(250)
