import json
import re
from collections.abc import Callable
from typing import Any

from playdate.auth import get_caller
from playdate.handlers import events, invites, participants, users
from playdate.responses import error
from playdate.types import Item, Response

ROUTES = [
    ("GET", "/events", events.list_events),
    ("POST", "/events", events.create_event),
    ("GET", "/events/{eventId}", events.get_event),
    ("PUT", "/events/{eventId}", events.update_event),
    ("DELETE", "/events/{eventId}", events.delete_event),
    ("PUT", "/events/{eventId}/participants/me", participants.join),
    ("DELETE", "/events/{eventId}/participants/me", participants.leave),
    ("GET", "/users", users.list_users),
    ("GET", "/users/me", users.get_me),
    ("PUT", "/users/me", users.update_me),
    ("PUT", "/users/{userId}/level", users.set_user_level),
    ("GET", "/invites", invites.list_invites),
    ("POST", "/invites", invites.create_invite),
    ("DELETE", "/invites/{email}", invites.delete_invite),
]

COMPILED = [
    (method, re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$"), handler)
    for method, path, handler in ROUTES
]


def match_route(method: str | None, path: str) -> tuple[Callable | None, dict[str, str] | None]:
    for route_method, pattern, handler in COMPILED:
        m = pattern.match(path)
        if m and route_method == method:
            return handler, m.groupdict()
    return None, None


# Expects API Gateway payload format 1.0 (httpMethod/path); the HTTP API integration must pin it.
def lambda_handler(event: Item, context: Any) -> Response:
    handler, params = match_route(event.get("httpMethod"), event.get("path", ""))
    if handler is None:
        return error(404, "Route not found")

    caller = get_caller(event)
    if caller is None:
        return error(401, "Unauthorized")

    body = None
    if event.get("body"):
        try:
            body = json.loads(event["body"])
        except ValueError:
            return error(400, "Body must be valid JSON")

    return handler(caller, params, body)
