from playdate import repo
from playdate.responses import error, json_response
from playdate.rules import LEVELS, compute_status


def list_users(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    return json_response(200, repo.list_users())


def get_me(caller, params, body):
    return json_response(200, caller)


def set_user_level(caller, params, body):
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
