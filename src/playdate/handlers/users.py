from playdate.auth import STUB_USERS
from playdate.responses import error, json_response
from playdate.rules import LEVELS


def list_users(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    return json_response(200, list(STUB_USERS.values()))


def get_me(caller, params, body):
    return json_response(200, caller)


def set_user_level(caller, params, body):
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    user = STUB_USERS.get(params["userId"])
    if user is None:
        return error(404, "User not found")
    if not isinstance(body, dict) or set(body) != {"level"} or body["level"] not in LEVELS:
        return error(400, "Body must be {\"level\": \"none\" | \"wrangler\" | \"lead\"}")
    return json_response(200, {**user, "level": body["level"]})
