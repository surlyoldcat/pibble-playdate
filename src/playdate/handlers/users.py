import re
from typing import Any

from playdate import cognito, repo
from playdate.responses import error, json_response
from playdate.rules import LEVELS, compute_status
from playdate.types import Item, Response

MAX_DISPLAY_NAME = 50
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def list_users(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    return json_response(200, repo.list_users())


def create_user(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    if not isinstance(body, dict) or set(body) != {"email", "displayName", "level"}:
        return error(400, 'Body must be {"email": ..., "displayName": ..., "level": ...}')
    email = body["email"].strip().lower() if isinstance(body["email"], str) else ""
    name = body["displayName"].strip() if isinstance(body["displayName"], str) else ""
    if not EMAIL_RE.match(email):
        return error(400, "Invalid email address")
    if not 1 <= len(name) <= MAX_DISPLAY_NAME:
        return error(400, f"Display name must be 1-{MAX_DISPLAY_NAME} characters")
    if body["level"] not in LEVELS:
        return error(400, 'Level must be "none", "wrangler" or "lead"')

    try:
        user_id = cognito.create_user(email)
    except cognito.UserExistsError:
        return error(409, f"A user with email {email} already exists")
    user = {
        "userId": user_id,
        "displayName": name,
        "email": email,
        "addedAt": repo.now_iso(),
        "level": body["level"],
        "isAdmin": False,
    }
    repo.put_user(user)
    return json_response(201, user)


def get_me(caller: Item, params: dict[str, str], body: Any) -> Response:
    return json_response(200, caller)


def update_me(caller: Item, params: dict[str, str], body: Any) -> Response:
    name = body.get("displayName") if isinstance(body, dict) and set(body) == {"displayName"} else None
    name = name.strip() if isinstance(name, str) else ""
    if not 1 <= len(name) <= MAX_DISPLAY_NAME:
        return error(400, f'Body must be {{"displayName": "<1-{MAX_DISPLAY_NAME} characters>"}}')

    caller["displayName"] = name
    repo.put_user(caller)
    for event in repo.list_upcoming_events():
        mine = [p for p in event["participants"] if p["userId"] == caller["userId"]]
        if not mine:
            continue
        for p in mine:
            p["displayName"] = name
        repo.put_event(event)
    return json_response(200, caller)


def set_user_level(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    user = repo.get_user(params["userId"])
    if user is None:
        return error(404, "User not found")
    if not isinstance(body, dict) or set(body) != {"level"} or body["level"] not in LEVELS:
        return error(400, "Body must be {\"level\": \"none\" | \"wrangler\" | \"lead\"}")

    level = body["level"]
    user["level"] = level
    repo.put_user(user)

    for event in repo.list_upcoming_events():
        participants = event["participants"]
        if all(p["userId"] != user["userId"] for p in participants):
            continue
        if level == "none":
            event["participants"] = [p for p in participants if p["userId"] != user["userId"]]
        else:
            for p in participants:
                if p["userId"] == user["userId"]:
                    p["level"] = level
        event["status"] = compute_status(event["participants"])
        repo.put_event(event)

    return json_response(200, user)
