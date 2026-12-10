from playdate import repo
from playdate.types import Item


def get_caller(event: Item) -> Item | None:
    headers = event.get("headers") or {}
    user_id = next((v for k, v in headers.items() if k.lower() == "x-user-id"), None)
    if not user_id:
        return None
    return repo.get_user(user_id)
