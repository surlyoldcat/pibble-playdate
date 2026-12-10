from playdate import repo
from playdate.responses import error, json_response
from playdate.rules import can_join, compute_status


def join(caller, params, body):
    if not can_join(caller["level"]):
        return error(403, "Level must be wrangler or lead to join")
    event = repo.get_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    if all(p["userId"] != caller["userId"] for p in event["participants"]):
        event["participants"].append(
            {
                "userId": caller["userId"],
                "displayName": caller["displayName"],
                "level": caller["level"],
            }
        )
    event["status"] = compute_status(event["participants"])
    repo.put_event(event)
    return json_response(200, event)


def leave(caller, params, body):
    event = repo.get_event(params["eventId"])
    if event is None:
        return error(404, "Event not found")
    event["participants"] = [p for p in event["participants"] if p["userId"] != caller["userId"]]
    event["status"] = compute_status(event["participants"])
    repo.put_event(event)
    return json_response(200, event)
