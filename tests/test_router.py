import json

from playdate.router import lambda_handler


def call(method, path, user=None, body=None):
    event = {
        "httpMethod": method,
        "path": path,
        "headers": {"X-User-Id": user} if user else None,
        "body": json.dumps(body) if body is not None else None,
    }
    resp = lambda_handler(event, None)
    return resp["statusCode"], json.loads(resp["body"]) if resp["body"] else None


EVENT_INPUT = {"title": "T", "location": "L", "startsAt": "2027-01-01T18:00:00Z"}


def test_unknown_route_404():
    assert call("GET", "/nope", "admin")[0] == 404
    assert call("PATCH", "/events", "admin")[0] == 404


def test_missing_header_401():
    status, body = call("GET", "/events")
    assert status == 401
    assert "message" in body


def test_unknown_user_401():
    assert call("GET", "/events", "nobody")[0] == 401


def test_invalid_json_400():
    event = {"httpMethod": "POST", "path": "/events", "headers": {"x-user-id": "admin"}, "body": "{"}
    assert lambda_handler(event, None)["statusCode"] == 400


def test_events_happy_paths():
    status, events = call("GET", "/events", "newbie")
    assert status == 200 and [e["id"] for e in events] == ["e1", "e2"]
    status, event = call("GET", "/events/e1", "newbie")
    assert status == 200 and event["id"] == "e1"
    assert call("GET", "/events/zzz", "newbie")[0] == 404

    status, event = call("POST", "/events", "admin", EVENT_INPUT)
    assert status == 201 and event["status"] == "unconfirmed" and event["participants"] == []
    status, event = call("PUT", "/events/e1", "admin", EVENT_INPUT)
    assert status == 200 and event["title"] == "T"
    assert call("DELETE", "/events/e1", "admin") == (204, None)


def test_event_admin_only_and_validation():
    assert call("POST", "/events", "lead", EVENT_INPUT)[0] == 403
    assert call("PUT", "/events/e1", "lead", EVENT_INPUT)[0] == 403
    assert call("DELETE", "/events/e1", "lead")[0] == 403
    assert call("POST", "/events", "admin", {"title": "T"})[0] == 400
    assert call("POST", "/events", "admin", {**EVENT_INPUT, "extra": 1})[0] == 400
    assert call("POST", "/events", "admin", {**EVENT_INPUT, "startsAt": "soon"})[0] == 400
    assert call("PUT", "/events/zzz", "admin", EVENT_INPUT)[0] == 404


def test_join_and_leave():
    status, event = call("PUT", "/events/e1/participants/me", "wrangler")
    assert status == 200
    assert [p["userId"] for p in event["participants"]] == ["lead", "wrangler"]
    status, event = call("PUT", "/events/e1/participants/me", "lead")
    assert len(event["participants"]) == 1

    status, event = call("DELETE", "/events/e2/participants/me", "wrangler")
    assert status == 200 and len(event["participants"]) == 2
    assert event["status"] == "unconfirmed"


def test_join_forbidden_at_level_none_but_leave_allowed():
    assert call("PUT", "/events/e1/participants/me", "newbie")[0] == 403
    assert call("DELETE", "/events/e1/participants/me", "newbie")[0] == 200
    assert call("PUT", "/events/zzz/participants/me", "lead")[0] == 404
    assert call("DELETE", "/events/zzz/participants/me", "lead")[0] == 404


def test_users_happy_paths():
    status, me = call("GET", "/users/me", "wrangler")
    assert status == 200 and me["level"] == "wrangler"
    status, users = call("GET", "/users", "admin")
    assert status == 200 and len(users) == 4
    status, user = call("PUT", "/users/newbie/level", "admin", {"level": "wrangler"})
    assert status == 200 and user["level"] == "wrangler"


def test_users_permissions_and_validation():
    assert call("GET", "/users", "lead")[0] == 403
    assert call("PUT", "/users/newbie/level", "lead", {"level": "lead"})[0] == 403
    assert call("PUT", "/users/newbie/level", "admin", {"level": "boss"})[0] == 400
    assert call("PUT", "/users/newbie/level", "admin", {})[0] == 400
    assert call("PUT", "/users/zzz/level", "admin", {"level": "lead"})[0] == 404
