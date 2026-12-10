from typing import Any

import pytest

from tests.integration.conftest import API_URL, ApiCall, iso


def new_event(api: ApiCall, days: int = 30, **overrides: Any) -> dict[str, Any]:
    body = {"title": "Play", "location": "Park", "startsAt": iso(days), **overrides}
    status, event = api("POST", "/events", "admin", body)
    assert status == 201
    return event


def join_all(api: ApiCall, event_id: str, users: list[str]) -> dict[str, Any]:
    event = None
    for user in users:
        status, event = api("PUT", f"/events/{event_id}/participants/me", user)
        assert status == 200
    return event


def get(api: ApiCall, event_id: str) -> dict[str, Any]:
    status, event = api("GET", f"/events/{event_id}", "admin")
    assert status == 200
    return event


def test_auth(api: ApiCall) -> None:
    assert api("GET", "/events")[0] == 401
    assert api("GET", "/users/me")[0] == 401
    body = {"title": "T", "location": "L", "startsAt": iso(5)}
    assert api("POST", "/events", "lead1", body)[0] == 403
    assert api("PUT", "/events/x", "lead1", body)[0] == 403
    assert api("DELETE", "/events/x", "lead1")[0] == 403
    assert api("GET", "/users", "lead1")[0] == 403
    assert api("PUT", "/users/newbie/level", "lead1", {"level": "lead"})[0] == 403


def test_event_crud(api: ApiCall) -> None:
    event = new_event(api, notes="bring water")
    assert event["status"] == "unconfirmed" and event["participants"] == []
    assert get(api, event["id"])["notes"] == "bring water"

    body = {"title": "Renamed", "location": "Beach", "startsAt": iso(40)}
    status, updated = api("PUT", f"/events/{event['id']}", "admin", body)
    assert status == 200 and updated["title"] == "Renamed" and "notes" not in updated
    assert get(api, event["id"])["startsAt"] == body["startsAt"]

    assert api("DELETE", f"/events/{event['id']}", "admin") == (204, None)
    assert api("GET", f"/events/{event['id']}", "admin")[0] == 404
    assert api("DELETE", f"/events/{event['id']}", "admin")[0] == 404


def test_list_is_soonest_first_and_excludes_past(api: ApiCall) -> None:
    late = new_event(api, days=60)
    soon = new_event(api, days=10)
    past = new_event(api, days=-10)
    mid = new_event(api, days=30)
    status, events = api("GET", "/events", "newbie")
    ids = [e["id"] for e in events]
    assert status == 200
    assert past["id"] not in ids
    mine = [i for i in ids if i in {late["id"], soon["id"], mid["id"]}]
    assert mine == [soon["id"], mid["id"], late["id"]]
    assert api("GET", f"/events/{past['id']}", "newbie")[0] == 200


def test_update_start_time_reorders_list(api: ApiCall) -> None:
    a = new_event(api, days=10)
    b = new_event(api, days=20)
    body = {"title": "Play", "location": "Park", "startsAt": iso(5)}
    api("PUT", f"/events/{b['id']}", "admin", body)
    _, events = api("GET", "/events", "admin")
    ids = [e["id"] for e in events if e["id"] in {a["id"], b["id"]}]
    assert ids == [b["id"], a["id"]]


def test_join_forbidden_at_none_leave_allowed(api: ApiCall) -> None:
    event = new_event(api)
    assert api("PUT", f"/events/{event['id']}/participants/me", "newbie")[0] == 403
    assert api("DELETE", f"/events/{event['id']}/participants/me", "newbie")[0] == 200
    assert api("PUT", "/events/nope/participants/me", "lead1")[0] == 404
    assert api("DELETE", "/events/nope/participants/me", "lead1")[0] == 404


@pytest.mark.parametrize("user", ["wrangler1", "lead1"])
def test_join_and_leave_are_idempotent(api: ApiCall, user: str) -> None:
    event = new_event(api)
    path = f"/events/{event['id']}/participants/me"
    api("PUT", path, user)
    status, joined = api("PUT", path, user)
    assert status == 200 and [p["userId"] for p in joined["participants"]] == [user]
    assert api("DELETE", path, user)[0] == 200
    status, left = api("DELETE", path, user)
    assert status == 200 and left["participants"] == []
    assert get(api, event["id"])["participants"] == []


@pytest.mark.parametrize(
    "users,expected",
    [
        (["lead1", "lead2", "lead3"], "confirmed"),
        (["wrangler1", "wrangler2", "lead1"], "confirmed"),
        (["wrangler1", "wrangler2", "wrangler3"], "unconfirmed"),
        (["lead1", "wrangler1"], "unconfirmed"),
    ],
)
def test_status_is_computed_and_stored(api: ApiCall, users: list[str], expected: str) -> None:
    event = new_event(api)
    returned = join_all(api, event["id"], users)
    assert returned["status"] == expected
    assert get(api, event["id"])["status"] == expected


def test_leave_recomputes_status(api: ApiCall) -> None:
    event = new_event(api)
    join_all(api, event["id"], ["wrangler1", "wrangler2", "lead1"])
    assert get(api, event["id"])["status"] == "confirmed"
    api("DELETE", f"/events/{event['id']}/participants/me", "lead1")
    assert get(api, event["id"])["status"] == "unconfirmed"


def test_level_change_updates_upcoming_not_past(api: ApiCall) -> None:
    upcoming = new_event(api, days=10)
    past = new_event(api, days=-10)
    join_all(api, upcoming["id"], ["wrangler1"])
    join_all(api, past["id"], ["wrangler1"])

    status, user = api("PUT", "/users/wrangler1/level", "admin", {"level": "lead"})
    assert status == 200 and user["level"] == "lead"
    assert api("GET", "/users/me", "wrangler1")[1]["level"] == "lead"
    assert get(api, upcoming["id"])["participants"][0]["level"] == "lead"
    assert get(api, past["id"])["participants"][0]["level"] == "wrangler"


def test_level_change_recomputes_status(api: ApiCall) -> None:
    event = new_event(api)
    join_all(api, event["id"], ["wrangler1", "wrangler2", "wrangler3"])
    assert get(api, event["id"])["status"] == "unconfirmed"
    api("PUT", "/users/wrangler1/level", "admin", {"level": "lead"})
    assert get(api, event["id"])["status"] == "confirmed"
    api("PUT", "/users/wrangler1/level", "admin", {"level": "wrangler"})
    assert get(api, event["id"])["status"] == "unconfirmed"


def test_level_none_removes_from_upcoming_only(api: ApiCall) -> None:
    upcoming = new_event(api, days=10)
    past = new_event(api, days=-10)
    join_all(api, upcoming["id"], ["lead1", "wrangler1", "wrangler2"])
    join_all(api, past["id"], ["lead1"])
    assert get(api, upcoming["id"])["status"] == "confirmed"

    api("PUT", "/users/lead1/level", "admin", {"level": "none"})
    after = get(api, upcoming["id"])
    assert [p["userId"] for p in after["participants"]] == ["wrangler1", "wrangler2"]
    assert after["status"] == "unconfirmed"
    assert [p["userId"] for p in get(api, past["id"])["participants"]] == ["lead1"]
    assert api("PUT", f"/events/{upcoming['id']}/participants/me", "lead1")[0] == 403


def test_users_endpoints(api: ApiCall) -> None:
    status, users = api("GET", "/users", "admin")
    assert status == 200 and {"admin", "newbie"} <= {u["userId"] for u in users}
    assert api("GET", "/users/me", "newbie")[1]["level"] == "none"
    assert api("PUT", "/users/nobody/level", "admin", {"level": "lead"})[0] == 404
    assert api("PUT", "/users/newbie/level", "admin", {"level": "boss"})[0] == 400


def test_invites_endpoints(api: ApiCall) -> None:
    email = "pd34-invite-test@example.com"
    status, invite = api("POST", "/invites", "admin", {"email": email})
    assert status == 201 and invite["email"] == email
    try:
        assert api("POST", "/invites", "admin", {"email": email})[0] == 409
        assert email in {i["email"] for i in api("GET", "/invites", "admin")[1]}
        assert "PK" not in invite
    finally:
        assert api("DELETE", f"/invites/{email}", "admin")[0] == 204
    assert email not in {i["email"] for i in api("GET", "/invites", "admin")[1]}


@pytest.mark.skipif(bool(API_URL), reason="needs Cognito tokens for a new user (PD-38)")
def test_first_call_creates_profile_and_uses_invite(api: ApiCall) -> None:
    assert api("POST", "/invites", "admin", {"email": "newcomer@example.com"})[0] == 201
    status, me = api("GET", "/users/me", "newcomer")
    assert status == 200 and me["level"] == "none" and me["email"] == "newcomer@example.com"
    invites = {i["email"]: i for i in api("GET", "/invites", "admin")[1]}
    assert invites["newcomer@example.com"]["usedAt"]
    assert api("DELETE", "/invites/newcomer@example.com", "admin")[0] == 409
    status, me = api("PUT", "/users/me", "newcomer", {"displayName": "Nova"})
    assert status == 200 and api("GET", "/users/me", "newcomer")[1]["displayName"] == "Nova"
