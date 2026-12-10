import os
import re
import urllib.request
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from tests.cognito_users import CognitoUsers

SITE_URL = os.environ.get("PLAYDATE_SITE_URL", "").rstrip("/")

ApiCall = Callable[..., tuple[int, Any]]


def iso(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(scope="session")
def api_url() -> str:
    with urllib.request.urlopen(f"{SITE_URL}/config.js") as resp:
        return re.search(r'"(https://[^"]+)"', resp.read().decode()).group(1)


UI_USERS = {
    "admin": ("Ada Admin", "lead", True),
    "alex": ("Alex Rivera", "lead", False),
    "priya": ("Priya Patel", "lead", False),
    "sam": ("Sam Chen", "wrangler", False),
    "jordan": ("Jordan Lee", "wrangler", False),
    "casey": ("Casey Brooks", "none", False),
}


@pytest.fixture(scope="session")
def users() -> Iterator[CognitoUsers]:
    users = CognitoUsers("pd-uitest")
    try:
        for key, (name, level, is_admin) in UI_USERS.items():
            users.create(key, name, level, is_admin)
        yield users
    finally:
        users.delete_all()


@pytest.fixture(scope="session")
def api(api_url: str, users: CognitoUsers) -> ApiCall:
    def call(method: str, path: str, user: str = "admin", body: Any = None) -> tuple[int, Any]:
        return users.call(api_url, method, path, user, body)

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
def signed_out_page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context()
    page = context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(SITE_URL)
    page.wait_for_selector("#view h1")
    yield page
    context.close()


@pytest.fixture
def page(signed_out_page: Page, users: CognitoUsers) -> Page:
    act_as(signed_out_page, users, "admin")
    return signed_out_page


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


# Signs in by storing the user's tokens where web/auth.js keeps them.
def act_as(page: Page, users: CognitoUsers, key: str) -> None:
    page.evaluate(
        "t => localStorage.setItem('playdate.tokens', JSON.stringify(t))", users.users[key].tokens
    )
    with page.expect_response(lambda r: r.url.endswith("/users/me")):
        page.reload()
    page.wait_for_selector("#who-name:visible")
