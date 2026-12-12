import json
from typing import Any

from playdate.router import lambda_handler
from tests.conftest import Store, claims_context


def call(
    method: str, path: str, user: str | None = None, body: Any = None
) -> tuple[int, Any]:
    event = {
        "httpMethod": method,
        "path": path,
        "requestContext": claims_context(user),
        "body": json.dumps(body) if body is not None else None,
    }
    resp = lambda_handler(event, None)
    return resp["statusCode"], json.loads(resp["body"]) if resp["body"] else None


EVENT_INPUT = {"title": "T", "location": "L", "startsAt": "2027-01-01T18:00:00Z"}


def test_unknown_route_404(db: Store) -> None:
    assert call("GET", "/nope", "admin")[0] == 404
    assert call("PATCH", "/events", "admin")[0] == 404


def test_missing_claims_401(db: Store) -> None:
    status, body = call("GET", "/events")
    assert status == 401
    assert "message" in body


def test_new_user_gets_profile_at_level_none(db: Store) -> None:
    assert call("GET", "/events", "newcomer")[0] == 200
    status, me = call("GET", "/users/me", "newcomer")
    assert status == 200 and me["level"] == "none" and me["isAdmin"] is False
    assert call("PUT", "/events/e2/participants/me", "newcomer")[0] == 403


def test_invalid_json_400(db: Store) -> None:
    event = {"httpMethod": "POST", "path": "/events", "requestContext": claims_context("admin"), "body": "{"}
    assert lambda_handler(event, None)["statusCode"] == 400


def test_list_events_upcoming_only_sorted(db: Store) -> None:
    status, events = call("GET", "/events", "newbie")
    assert status == 200 and [e["id"] for e in events] == ["e1", "e2"]


def test_get_event(db: Store) -> None:
    status, event = call("GET", "/events/e1", "newbie")
    assert status == 200 and event["id"] == "e1" and len(event["participants"]) == 1
    assert "PK" not in event and "eventId" not in event
    assert call("GET", "/events/past", "newbie")[0] == 200
    assert call("GET", "/events/zzz", "newbie")[0] == 404


def test_create_update_delete_event(db: Store) -> None:
    status, event = call("POST", "/events", "admin", {**EVENT_INPUT, "startsAt": "2999-03-01T10:00:00-08:00"})
    assert status == 201 and event["status"] == "unconfirmed" and event["participants"] == []
    assert event["startsAt"] == "2999-03-01T18:00:00Z"
    assert db["events"][event["id"]]["title"] == "T"

    status, updated = call("PUT", f"/events/{event['id']}", "admin", {**EVENT_INPUT, "startsAt": "2999-04-01T18:00:00Z", "notes": "n"})
    assert status == 200 and updated["startsAt"] == "2999-04-01T18:00:00Z" and updated["notes"] == "n"
    status, updated = call("PUT", f"/events/{event['id']}", "admin", {**EVENT_INPUT, "startsAt": "2999-04-01T18:00:00Z"})
    assert "notes" not in updated

    assert call("DELETE", f"/events/{event['id']}", "admin") == (204, None)
    assert event["id"] not in db["events"]
    assert call("DELETE", "/events/zzz", "admin")[0] == 404


def test_update_keeps_participants_and_reorders(db: Store) -> None:
    status, event = call("PUT", "/events/e1", "admin", {**EVENT_INPUT, "startsAt": "2999-03-01T18:00:00Z"})
    assert status == 200 and len(event["participants"]) == 1
    status, events = call("GET", "/events", "admin")
    assert [e["id"] for e in events] == ["e2", "e1"]


def test_event_admin_only_and_validation(db: Store) -> None:
    assert call("POST", "/events", "lead", EVENT_INPUT)[0] == 403
    assert call("PUT", "/events/e1", "lead", EVENT_INPUT)[0] == 403
    assert call("DELETE", "/events/e1", "lead")[0] == 403
    assert call("POST", "/events", "admin", {"title": "T"})[0] == 400
    assert call("POST", "/events", "admin", {**EVENT_INPUT, "extra": 1})[0] == 400
    assert call("POST", "/events", "admin", {**EVENT_INPUT, "startsAt": "soon"})[0] == 400
    assert call("POST", "/events", "admin", {**EVENT_INPUT, "startsAt": "2999-01-01T18:00:00"})[0] == 400
    assert call("PUT", "/events/zzz", "admin", EVENT_INPUT)[0] == 404


def test_join_and_leave(db: Store) -> None:
    status, event = call("PUT", "/events/e1/participants/me", "wrangler")
    assert status == 200
    assert [p["userId"] for p in event["participants"]] == ["lead", "wrangler"]
    assert db["events"]["e1"]["participants"][1]["level"] == "wrangler"
    status, event = call("PUT", "/events/e1/participants/me", "wrangler")
    assert len(event["participants"]) == 2

    status, event = call("DELETE", "/events/e1/participants/me", "wrangler")
    assert status == 200 and [p["userId"] for p in event["participants"]] == ["lead"]


def test_status_transitions(db: Store) -> None:
    call("PUT", "/events/e2/participants/me", "wrangler")
    call("PUT", "/events/e2/participants/me", "admin")
    _, event = call("PUT", "/events/e2/participants/me", "lead")
    assert event["status"] == "confirmed" and db["events"]["e2"]["status"] == "confirmed"
    _status, event = call("DELETE", "/events/e2/participants/me", "lead")
    assert event["status"] == "unconfirmed" and db["events"]["e2"]["status"] == "unconfirmed"


def test_no_lead_stays_unconfirmed(db: Store) -> None:
    db["users"]["admin"]["level"] = "wrangler"
    db["users"]["lead"]["level"] = "wrangler"
    for user in ("wrangler", "admin", "lead"):
        _status, event = call("PUT", "/events/e2/participants/me", user)
    assert len(event["participants"]) == 3 and event["status"] == "unconfirmed"


def test_join_forbidden_at_level_none_but_leave_allowed(db: Store) -> None:
    assert call("PUT", "/events/e1/participants/me", "newbie")[0] == 403
    assert call("DELETE", "/events/e1/participants/me", "newbie")[0] == 200
    assert call("PUT", "/events/zzz/participants/me", "lead")[0] == 404
    assert call("DELETE", "/events/zzz/participants/me", "lead")[0] == 404


def test_users_me_and_list(db: Store) -> None:
    status, me = call("GET", "/users/me", "wrangler")
    assert status == 200 and me["level"] == "wrangler"
    status, users = call("GET", "/users", "admin")
    assert status == 200 and len(users) == 4


NEW_USER = {"email": "  Pat@Example.COM ", "displayName": " Pat ", "level": "wrangler"}


def test_create_user(db: Store) -> None:
    status, user = call("POST", "/users", "admin", NEW_USER)
    assert status == 201
    assert user["userId"] == "sub-pat@example.com" and user["email"] == "pat@example.com"
    assert user["displayName"] == "Pat" and user["level"] == "wrangler" and user["isAdmin"] is False
    assert db["users"][user["userId"]] == user
    status, body = call("POST", "/users", "admin", NEW_USER)
    assert status == 409 and "already exists" in body["message"]


def test_create_user_admin_only(db: Store) -> None:
    assert call("POST", "/users", "lead", NEW_USER)[0] == 403


def test_create_user_validation(db: Store) -> None:
    bad = [
        {},
        ["x"],
        {**NEW_USER, "extra": 1},
        {**NEW_USER, "email": "nope"},
        {**NEW_USER, "email": 5},
        {**NEW_USER, "displayName": "  "},
        {**NEW_USER, "displayName": "x" * 51},
        {**NEW_USER, "level": "boss"},
    ]
    for body in bad:
        assert call("POST", "/users", "admin", body)[0] == 400, body
    assert len(db["users"]) == 4


def test_set_level_updates_upcoming_not_past(db: Store) -> None:
    status, user = call("PUT", "/users/wrangler/level", "admin", {"level": "lead"})
    assert status == 200 and user["level"] == "lead" and db["users"]["wrangler"]["level"] == "lead"
    call("PUT", "/events/e1/participants/me", "wrangler")
    call("PUT", "/users/wrangler/level", "admin", {"level": "lead"})
    assert [p["level"] for p in db["events"]["e1"]["participants"]] == ["lead", "lead"]
    assert db["events"]["past"]["participants"][0]["level"] == "wrangler"


def test_set_level_none_removes_from_upcoming_and_recomputes(db: Store) -> None:
    for user in ("wrangler", "admin"):
        call("PUT", "/events/e1/participants/me", user)
    assert db["events"]["e1"]["status"] == "confirmed"
    call("PUT", "/users/admin/level", "admin", {"level": "none"})
    assert [p["userId"] for p in db["events"]["e1"]["participants"]] == ["lead", "wrangler"]
    assert db["events"]["e1"]["status"] == "unconfirmed"
    assert [p["userId"] for p in db["events"]["past"]["participants"]] == ["wrangler"]
    call("PUT", "/users/wrangler/level", "admin", {"level": "none"})
    assert [p["userId"] for p in db["events"]["past"]["participants"]] == ["wrangler"]


def test_set_level_downgrade_lead_unconfirms(db: Store) -> None:
    for user in ("wrangler", "admin"):
        call("PUT", "/events/e1/participants/me", user)
    call("PUT", "/users/lead/level", "admin", {"level": "wrangler"})
    call("PUT", "/users/admin/level", "admin", {"level": "wrangler"})
    assert db["events"]["e1"]["status"] == "unconfirmed"


def test_users_permissions_and_validation(db: Store) -> None:
    assert call("GET", "/users", "lead")[0] == 403
    assert call("PUT", "/users/newbie/level", "lead", {"level": "lead"})[0] == 403
    assert call("PUT", "/users/newbie/level", "admin", {"level": "boss"})[0] == 400
    assert call("PUT", "/users/newbie/level", "admin", {})[0] == 400
    assert call("PUT", "/users/zzz/level", "admin", {"level": "lead"})[0] == 404


def test_update_me_display_name(db: Store) -> None:
    status, me = call("PUT", "/users/me", "lead", {"displayName": "  Lena  "})
    assert status == 200 and me["displayName"] == "Lena"
    assert db["users"]["lead"]["displayName"] == "Lena"
    assert db["events"]["e1"]["participants"][0]["displayName"] == "Lena"
    for body in ({}, {"displayName": ""}, {"displayName": "x" * 51}, {"displayName": 3}, {"displayName": "a", "x": 1}):
        assert call("PUT", "/users/me", "lead", body)[0] == 400
