from typing import Any

from playdate import repo
from playdate.types import Item


def get_claims(event: Item) -> dict[str, Any]:
    authorizer = (event.get("requestContext") or {}).get("authorizer") or {}
    return (authorizer.get("jwt") or authorizer).get("claims") or {}


# The JWT authorizer has already validated the token; userId is the Cognito sub.
def get_caller(event: Item) -> Item | None:
    claims = get_claims(event)
    user_id = claims.get("sub")
    if not user_id:
        return None
    user = repo.get_user(user_id)
    if user is None:
        user = create_profile(user_id, claims.get("email", ""))
    return user


def create_profile(user_id: str, email: str) -> Item:
    email = email.strip().lower()
    user = {
        "userId": user_id,
        "displayName": email.split("@")[0] or "New user",
        "email": email,
        "addedAt": repo.now_iso(),
        "level": "none",
        "isAdmin": False,
    }
    repo.put_user(user)
    if email:
        repo.mark_invite_used(email)
    return user
