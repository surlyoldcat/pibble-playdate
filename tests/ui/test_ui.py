import json
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import Browser, Dialog, Page, Route, expect

from tests.cognito_users import CognitoUsers
from tests.ui.conftest import SITE_URL, ApiCall, act_as

pytestmark = pytest.mark.skipif(not SITE_URL, reason="set PLAYDATE_SITE_URL to run UI tests")

MakeEvent = Callable[..., dict[str, Any]]


def level_url(users: CognitoUsers) -> Callable[[Any], bool]:
    return lambda r: r.url.endswith(f"/users/{users.users['sam'].sub}/level")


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


def test_join_and_leave(users: CognitoUsers, page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, users, "sam")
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


def test_join_and_leave_ask_for_confirmation(
    users: CognitoUsers, browser: Browser, make_event: MakeEvent
) -> None:
    event = make_event()
    context = browser.new_context()
    try:
        page = context.new_page()
        answer = {"accept": False}
        prompts: list[str] = []

        def on_dialog(dialog: Dialog) -> None:
            prompts.append(dialog.message)
            dialog.accept() if answer["accept"] else dialog.dismiss()

        page.on("dialog", on_dialog)
        page.goto(SITE_URL)
        act_as(page, users, "sam")
        open_event(page, event)

        page.click("#signup")
        expect(page.locator("#signup")).to_be_visible()
        expect(page.locator("ul.people li")).to_have_count(0)
        assert prompts[-1].startswith(f'Sign up for "{event["title"]}" on ')

        answer["accept"] = True
        page.click("#signup")
        expect(page.locator("#leave")).to_be_visible()

        answer["accept"] = False
        page.click("#leave")
        expect(page.locator("#leave")).to_be_visible()
        assert prompts[-1].startswith(f'Remove yourself from "{event["title"]}" on ')
        expect(page.locator("ul.people li", has_text="Sam Chen")).to_be_visible()
    finally:
        context.close()


def test_level_none_cannot_join(users: CognitoUsers, page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, users, "casey")
    open_event(page, event)
    expect(page.locator("#view")).to_contain_text("haven't been approved")
    expect(page.locator("#signup")).to_have_count(0)


def test_status_badge_transitions(
    users: CognitoUsers, page: Page, api: ApiCall, make_event: MakeEvent
) -> None:
    event = make_event()
    for user in ("sam", "jordan"):
        assert api("PUT", f"/events/{event['id']}/participants/me", user)[0] == 200
    act_as(page, users, "alex")
    open_event(page, event)
    expect(page.locator("#view .badge.warn")).to_contain_text("needs 1 more, needs a lead")
    page.click("#signup")
    expect(page.locator("#view .badge.ok")).to_have_text("Confirmed")
    page.click("#leave")
    expect(page.locator("#view .badge.warn")).to_contain_text("needs 1 more, needs a lead")


def test_non_admin_has_no_admin_ui(users: CognitoUsers, page: Page) -> None:
    act_as(page, users, "sam")
    page.goto(f"{SITE_URL}/#/")
    expect(page.locator("#view h1")).to_have_text("Upcoming Play Dates")
    expect(page.locator("text=New event")).to_have_count(0)
    page.goto(f"{SITE_URL}/#/new")
    expect(page.locator("#view")).to_contain_text("Only admins")
    page.goto(f"{SITE_URL}/#/users")
    expect(page.locator("#view")).to_contain_text("Only admins")


def test_admin_create_edit_delete(users: CognitoUsers, page: Page, api: ApiCall) -> None:
    title = f"UI crud {uuid.uuid4().hex[:8]}"
    act_as(page, users, "admin")
    try:
        page.goto(f"{SITE_URL}/#/new")
        default_day = (datetime.now(ZoneInfo("America/Los_Angeles")) + timedelta(days=3)).date()
        expect(page.locator("input[name=when]")).to_have_value(f"{default_day.isoformat()}T10:00")
        page.fill("input[name=title]", title)
        page.fill("input[name=when]", "2999-03-15T10:30")
        location = page.locator("input[name=location]")
        expect(location).to_have_value("BAS")
        expect(location).not_to_be_editable()
        page.fill("textarea[name=notes]", "Bring treats")
        page.click("button[type=submit]")
        expect(page.locator("#view h1")).to_have_text(title)
        expect(page.locator("#view")).to_contain_text("Mar 15, 2999, 10:30 AM PT")
        expect(page.locator("#view")).to_contain_text("Bring treats")
        expect(page.locator("#view .muted").first).to_have_text("BAS")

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
    users: CognitoUsers, page: Page, api: ApiCall, make_event: MakeEvent
) -> None:
    event = make_event()
    api("PUT", f"/events/{event['id']}/participants/me", "sam")
    act_as(page, users, "admin")
    try:
        page.goto(f"{SITE_URL}/#/users")
        select = page.locator(f'select[data-user="{users.users["sam"].sub}"]')
        expect(select).to_have_value("wrangler")
        with page.expect_response(level_url(users)):
            select.select_option("none")
        _, after = api("GET", f"/events/{event['id']}")
        assert after["participants"] == []
        assert api("GET", "/users/me", "sam")[1]["level"] == "none"
    finally:
        api("PUT", "/users/sam/level", "admin", {"level": "wrangler"})


def test_level_change_updates_embedded_level(
    users: CognitoUsers, page: Page, api: ApiCall, make_event: MakeEvent
) -> None:
    event = make_event()
    api("PUT", f"/events/{event['id']}/participants/me", "sam")
    api("PUT", f"/events/{event['id']}/participants/me", "jordan")
    act_as(page, users, "admin")
    try:
        page.goto(f"{SITE_URL}/#/users")
        with page.expect_response(level_url(users)):
            page.locator(f'select[data-user="{users.users["sam"].sub}"]').select_option("lead")
        open_event(page, event)
        expect(page.locator("ul.people li", has_text="Sam Chen").locator(".badge.lead")).to_be_visible()
    finally:
        api("PUT", "/users/sam/level", "admin", {"level": "wrangler"})


def test_forbidden_response_shows_error_banner(
    users: CognitoUsers, page: Page, make_event: MakeEvent
) -> None:
    event = make_event()
    act_as(page, users, "sam")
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


def test_network_failure_shows_error_banner(users: CognitoUsers, page: Page, make_event: MakeEvent) -> None:
    event = make_event()
    act_as(page, users, "sam")
    open_event(page, event)
    page.route("**/participants/me", lambda route: route.abort())
    page.click("#signup")
    expect(page.locator("#error")).to_contain_text("Network error")


def test_hosted_login_and_logout(signed_out_page: Page, users: CognitoUsers) -> None:
    page, user = signed_out_page, users.users["sam"]
    expect(page.locator("#view h1")).to_have_text("Welcome")
    page.click("#sign-in")
    page.wait_for_url("**amazoncognito.com/login**")
    page.locator('input[name="username"]:visible').fill(user.email)
    page.locator('input[name="password"]:visible').fill(user.password)
    page.locator('input[name="signInSubmitButton"]:visible').click()
    expect(page.locator("#who-name")).to_have_text("Sam Chen")
    expect(page.locator("#view h1")).to_have_text("Upcoming Play Dates")
    assert "code=" not in page.url
    page.click("#logout")
    expect(page.locator("#view h1")).to_have_text("Welcome")


def test_level_none_sees_pending_banner(page: Page, users: CognitoUsers) -> None:
    act_as(page, users, "casey")
    expect(page.locator("#view")).to_contain_text("An admin needs to approve your account")


# POST /users is mocked so no real Cognito accounts or invitation emails are created.
def test_admin_add_users(page: Page) -> None:
    posted = []

    def fake_create(route: Route) -> None:
        if route.request.method != "POST":
            route.continue_()
            return
        body = route.request.post_data_json
        posted.append(body)
        taken = body["email"] == "taken@example.com"
        route.fulfill(
            status=409 if taken else 201,
            content_type="application/json",
            headers={"access-control-allow-origin": "*"},
            body=json.dumps({"message": "A user with email taken@example.com already exists"} if taken else body),
        )

    page.route("**/users", fake_create)
    page.goto(f"{SITE_URL}/#/users")
    page.click("a[href='#/add-users']")
    page.click("#add-row")
    rows = page.locator(".new-user")
    for row, (email, name) in zip(
        (rows.nth(0), rows.nth(1)), [("new@example.com", "New Person"), ("taken@example.com", "Dup")]
    ):
        row.locator("[name=email]").fill(email)
        row.locator("[name=displayName]").fill(name)
    rows.nth(0).locator("[name=level]").select_option("lead")
    page.click("#add-users button[type=submit]")

    expect(rows).to_have_count(1)
    expect(rows.locator(".row-error")).to_contain_text("already exists")
    assert posted[0] == {"email": "new@example.com", "displayName": "New Person", "level": "lead"}
    assert posted[1]["level"] == "wrangler"

    rows.locator("[name=email]").fill("other@example.com")
    page.click("#add-users button[type=submit]")
    expect(page.locator("#view h1")).to_have_text("Users")


def test_signed_out_view_has_no_sign_up(signed_out_page: Page) -> None:
    expect(signed_out_page.locator("#sign-in")).to_be_visible()
    expect(signed_out_page.locator("#sign-up")).to_have_count(0)


def test_users_view_highlights_pending(page: Page) -> None:
    page.goto(f"{SITE_URL}/#/users")
    casey = page.locator("ul.people li", has_text="Casey Brooks")
    expect(casey).to_have_class("pending")
    expect(casey.locator(".badge.pending")).to_be_visible()
    expect(page.locator("ul.people li", has_text="Sam Chen")).not_to_have_class("pending")
    expect(page.locator("#view .note").first).to_contain_text("waiting for a level")
