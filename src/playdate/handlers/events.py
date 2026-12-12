import uuid
from datetime import UTC, datetime
from typing import Any

from botocore.exceptions import ClientError

from playdate import repo
from playdate.responses import error, json_response
from playdate.rules import compute_status
from playdate.types import Item, Response


def parse_starts_at(value: str) -> str | None:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_event_input(body: Any) -> str | None:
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
    if parse_starts_at(body["startsAt"]) is None:
        return "startsAt must be an ISO 8601 date-time with a timezone"
    return None


def list_events(caller: Item, params: dict[str, str], body: Any) -> Response:
    events = repo.list_upcoming_events()
    return json_response(200, sorted(events, key=lambda e: (e["startsAt"], e["id"])))


def get_event(caller: Item, params: dict[str, str], body: Any) -> Response:
    event = repo.get_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    return json_response(200, event)


def create_event(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    problem = validate_event_input(body)
    if problem:
        return error(400, problem)
    event = {
        **body,
        "id": uuid.uuid4().hex,
        "startsAt": parse_starts_at(body["startsAt"]),
        "participants": [],
        "createdBy": caller["userId"],
    }
    event["status"] = compute_status(event["participants"])
    try:
        repo.put_event(event, create=True)
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return error(409, "Event id collision, retry")
    return json_response(201, event)


def update_event(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    event = repo.get_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    problem = validate_event_input(body)
    if problem:
        return error(400, problem)
    event.pop("notes", None)
    event.update(body)
    event["startsAt"] = parse_starts_at(body["startsAt"])
    repo.put_event(event)
    return json_response(200, event)


def delete_event(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    if repo.get_event(params["eventId"]) is None:
        return error(404, "Event not found")
    repo.delete_event(params["eventId"])
    return json_response(204)
