import re
from typing import Any
from urllib.parse import unquote

from botocore.exceptions import ClientError

from playdate import repo
from playdate.responses import error, json_response
from playdate.types import Item, Response

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def list_invites(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    return json_response(200, repo.list_invites())


def create_invite(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    if not isinstance(body, dict) or set(body) != {"email"} or not isinstance(body["email"], str):
        return error(400, 'Body must be {"email": "<address>"}')
    email = normalize_email(body["email"])
    if not EMAIL_RE.match(email):
        return error(400, "Invalid email address")
    invite = {"email": email, "invitedAt": repo.now_iso(), "invitedBy": caller["userId"]}
    try:
        repo.create_invite(invite)
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return error(409, "Invite already exists")
    return json_response(201, invite)


def delete_invite(caller: Item, params: dict[str, str], body: Any) -> Response:
    if not caller["isAdmin"]:
        return error(403, "Admin only")
    email = normalize_email(unquote(params["email"]))
    invite = repo.get_invite(email)
    if invite is None:
        return error(404, "Invite not found")
    if invite.get("usedAt"):
        return error(409, "Invite already used")
    repo.delete_invite(email)
    return json_response(204)
