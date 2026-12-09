def _stub_user(user_id, display_name, level, is_admin=False):
    return {
        "userId": user_id,
        "displayName": display_name,
        "email": f"{user_id}@example.com",
        "addedAt": "2026-01-01T00:00:00Z",
        "level": level,
        "isAdmin": is_admin,
    }


STUB_USERS = {
    "admin": _stub_user("admin", "Ada Admin", "lead", True),
    "lead": _stub_user("lead", "Lee Lead", "lead"),
    "wrangler": _stub_user("wrangler", "Wes Wrangler", "wrangler"),
    "newbie": _stub_user("newbie", "Nia Newbie", "none"),
}


def get_caller(event):
    headers = event.get("headers") or {}
    user_id = next((v for k, v in headers.items() if k.lower() == "x-user-id"), None)
    user = STUB_USERS.get(user_id)
    return dict(user) if user else None
