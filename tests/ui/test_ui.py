import json
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from playwright.sync_api import Page, Route, expect

from tests.ui.conftest import SITE_URL, ApiCall, act_as

pytestmark = pytest.mark.skipif(not SITE_URL, reason="set PLAYDATE_SITE_URL to run UI tests")

MakeEvent = Callable[..., dict[str, Any]]


def open_event(page: Page, event: dict[str, Any]) -> None:
    page.goto(f"{SITE_URL}/#/event/{event['id']}")
    expect(page.locator("#view h1")).to_have_text(event["title"])


def test_list_shows_upcoming_not_past(page: Page, make_event: MakeEvent) -> None:
    upcoming = make_event(days=20)
    past = make_event(days=-20)
    page.goto(f"{SITE_URL}/#/")
    expect(page.locator(".card h2", has_text=upcoming["title"])).to_be_visible()
    expect(page.locator(".card h2", has_text=past["title"])).to_have_count(0)


def test_event_not_found(page: Page) -> None:
    page.goto(f"{SITE_URL}/#/event/doesnotexist")
    expect(page.locator("#view")).to_contain_text("Event not found")


def test_join_and_leave(page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, "sam")
    open_event(page, event)
    page.click("#signup")
    expect(page.locator("#leave")).to_be_visible()
    expect(page.locator("ul.people li", has_text="Sam Chen")).to_be_visible()

    page.goto(f"{SITE_URL}/#/")
    card = page.locator(".card", has_text=event["title"])
    expect(card).to_contain_text("You're in")
    expect(card).to_contain_text("1 signed up")

    card.click()
    page.click("#leave")
    expect(page.locator("#signup")).to_be_visible()
    expect(page.locator("ul.people li")).to_have_count(0)


def test_level_none_cannot_join(page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, "casey")
    open_event(page, event)
    expect(page.locator("#view")).to_contain_text("haven't been approved")
    expect(page.locator("#signup")).to_have_count(0)


def test_status_badge_transitions(page: Page, api: ApiCall, make_event: MakeEvent) -> None:
    event = make_event()
    for user in ("sam", "jordan"):
        assert api("PUT", f"/events/{event['id']}/participants/me", user)[0] == 200
    act_as(page, "alex")
    open_event(page, event)
    expect(page.locator("#view .badge.warn")).to_contain_text("needs 1 more, needs a lead")
    page.click("#signup")
    expect(page.locator("#view .badge.ok")).to_have_text("Confirmed")
    page.click("#leave")
    expect(page.locator("#view .badge.warn")).to_contain_text("needs 1 more, needs a lead")


def test_non_admin_has_no_admin_ui(page: Page) -> None:
    act_as(page, "sam")
    page.goto(f"{SITE_URL}/#/")
    expect(page.locator("#view h1")).to_have_text("Upcoming Play Dates")
    expect(page.locator("text=New event")).to_have_count(0)
    page.goto(f"{SITE_URL}/#/new")
    expect(page.locator("#view")).to_contain_text("Only admins")
    page.goto(f"{SITE_URL}/#/users")
    expect(page.locator("#view")).to_contain_text("Only admins")


def test_admin_create_edit_delete(page: Page, api: ApiCall) -> None:
    title = f"UI crud {uuid.uuid4().hex[:8]}"
    act_as(page, "admin")
    try:
        page.goto(f"{SITE_URL}/#/new")
        page.fill("input[name=title]", title)
        page.fill("input[name=when]", "2999-03-15T10:30")
        page.fill("input[name=location]", "Somewhere")
        page.fill("textarea[name=notes]", "Bring treats")
        page.click("button[type=submit]")
        expect(page.locator("#view h1")).to_have_text(title)
        expect(page.locator("#view")).to_contain_text("Mar 15, 2999, 10:30 AM PT")
        expect(page.locator("#view")).to_contain_text("Bring treats")

        page.click("text=Edit")
        page.fill("input[name=title]", title + " v2")
        page.click("button[type=submit]")
        expect(page.locator("#view h1")).to_have_text(title + " v2")

        page.click("#delete")
        expect(page.locator("#view h1")).to_have_text("Upcoming Play Dates")
        expect(page.locator(".card h2", has_text=title)).to_have_count(0)
    finally:
        _, events = api("GET", "/events")
        for e in events:
            if e["title"].startswith(title):
                api("DELETE", f"/events/{e['id']}")


def test_level_change_removes_user_from_upcoming(
    page: Page, api: ApiCall, make_event: MakeEvent
) -> None:
    event = make_event()
    api("PUT", f"/events/{event['id']}/participants/me", "sam")
    act_as(page, "admin")
    try:
        page.goto(f"{SITE_URL}/#/users")
        select = page.locator("select[data-user=sam]")
        expect(select).to_have_value("wrangler")
        with page.expect_response(lambda r: r.url.endswith("/users/sam/level")):
            select.select_option("none")
        _, after = api("GET", f"/events/{event['id']}")
        assert after["participants"] == []
        assert api("GET", "/users/me", "sam")[1]["level"] == "none"
    finally:
        api("PUT", "/users/sam/level", "admin", {"level": "wrangler"})


def test_level_change_updates_embedded_level(page: Page, api: ApiCall, make_event: MakeEvent) -> None:
    event = make_event()
    api("PUT", f"/events/{event['id']}/participants/me", "sam")
    api("PUT", f"/events/{event['id']}/participants/me", "jordan")
    act_as(page, "admin")
    try:
        page.goto(f"{SITE_URL}/#/users")
        with page.expect_response(lambda r: r.url.endswith("/users/sam/level")):
            page.locator("select[data-user=sam]").select_option("lead")
        open_event(page, event)
        expect(page.locator("ul.people li", has_text="Sam Chen").locator(".badge.lead")).to_be_visible()
    finally:
        api("PUT", "/users/sam/level", "admin", {"level": "wrangler"})


def test_forbidden_response_shows_error_banner(page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, "sam")
    open_event(page, event)

    def forbid(route: Route) -> None:
        route.fulfill(
            status=403,
            content_type="application/json",
            headers={"access-control-allow-origin": "*"},
            body=json.dumps({"message": "Level must be wrangler or lead to join"}),
        )

    page.route("**/participants/me", forbid)
    page.click("#signup")
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#error")).to_contain_text("Not allowed: Level must be wrangler or lead")


def test_network_failure_shows_error_banner(page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, "sam")
    open_event(page, event)
    page.route("**/participants/me", lambda route: route.abort())
    page.click("#signup")
    expect(page.locator("#error")).to_contain_text("Network error")
