from datetime import datetime

from playdate.responses import error, json_response
from playdate.rules import compute_status

STUB_EVENTS = {
    "e1": {
        "id": "e1",
        "title": "Saturday Play Date",
        "location": "Griffith Park",
        "startsAt": "2026-12-20T18:00:00Z",
        "notes": "Bring water",
        "status": "unconfirmed",
        "participants": [
            {"userId": "lead", "displayName": "Lee Lead", "level": "lead"},
        ],
    },
    "e2": {
        "id": "e2",
        "title": "Sunday Social",
        "location": "Venice Beach",
        "startsAt": "2026-12-27T18:00:00Z",
        "status": "confirmed",
        "participants": [
            {"userId": "lead", "displayName": "Lee Lead", "level": "lead"},
            {"userId": "wrangler", "displayName": "Wes Wrangler", "level": "wrangler"},
            {"userId": "admin", "displayName": "Ada Admin", "level": "lead"},
        ],
    },
}


def find_event(event_id):
    stub = STUB_EVENTS.get(event_id)
    if stub is None:
        return None
    return {**stub, "participants": [dict(p) for p in stub["participants"]]}


def validate_event_input(body):
    if not isinstance(body, dict):
        return "Body must be a JSON object"
    extra = set(body) - {"title", "location", "startsAt", "notes"}
    if extra:
        return "Unknown fields: " + ", ".join(sorted(extra))
    for field in ("title", "location", "startsAt"):
        if not isinstance(body.get(field), str) or not body[field]:
            return f"{field} is required"
    if "notes" in body and not isinstance(body["notes"], str):
        return "notes must be a string"
    try:
        datetime.fromisoformat(body["startsAt"])
    except ValueError:
        return "startsAt must be an ISO 8601 date-time"
    return None


def list_events(caller, params, body):
    return json_response(200, sorted(STUB_EVENTS.values(), key=lambda e: e["startsAt"]))


def get_event(caller, params, body):
    event = find_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    return json_response(200, event)


def create_event(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    problem = validate_event_input(body)
    if problem:
        return error(400, problem)
    event = {**body, "id": "new-event", "participants": []}
    event["status"] = compute_status(event["participants"])
    return json_response(201, event)


def update_event(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    event = find_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    problem = validate_event_input(body)
    if problem:
        return error(400, problem)
    event.update(body)
    return json_response(200, event)


def delete_event(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    if find_event(params["eventId"]) is None:
        return error(404, "Event not found")
    return json_response(204)
