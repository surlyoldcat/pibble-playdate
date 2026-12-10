import copy

import pytest

from playdate import repo


def make_user(user_id, display_name, level, is_admin=False):
    return {
        "userId": user_id,
        "displayName": display_name,
        "email": f"{user_id}@example.com",
        "addedAt": "2026-01-01T00:00:00Z",
        "level": level,
        "isAdmin": is_admin,
    }


def make_event(event_id, starts_at, participants=(), status="unconfirmed"):
    return {
        "id": event_id,
        "title": f"Event {event_id}",
        "location": "Park",
        "startsAt": starts_at,
        "status": status,
        "participants": list(participants),
    }


def participant(user):
    return {"userId": user["userId"], "displayName": user["displayName"], "level": user["level"]}


USERS = [
    make_user("admin", "Ada Admin", "lead", True),
    make_user("lead", "Lee Lead", "lead"),
    make_user("wrangler", "Wes Wrangler", "wrangler"),
    make_user("newbie", "Nia Newbie", "none"),
]
FUTURE = "2999-01-01T18:00:00Z"
FUTURE2 = "2999-02-01T18:00:00Z"
PAST = "2000-01-01T18:00:00Z"


@pytest.fixture
def db(monkeypatch):
    store = {"users": {u["userId"]: copy.deepcopy(u) for u in USERS}, "events": {}}
    by_id = {u["userId"]: u for u in USERS}
    store["events"]["e1"] = make_event("e1", FUTURE, [participant(by_id["lead"])])
    store["events"]["e2"] = make_event("e2", FUTURE2)
    store["events"]["past"] = make_event("past", PAST, [participant(by_id["wrangler"])])

    monkeypatch.setattr(repo, "get_user", lambda uid: copy.deepcopy(store["users"].get(uid)))
    monkeypatch.setattr(
        repo, "put_user", lambda u: store["users"].__setitem__(u["userId"], copy.deepcopy(u))
    )
    monkeypatch.setattr(
        repo, "list_users", lambda: sorted(copy.deepcopy(list(store["users"].values())), key=lambda u: u["displayName"])
    )
    monkeypatch.setattr(repo, "get_event", lambda eid: copy.deepcopy(store["events"].get(eid)))
    monkeypatch.setattr(
        repo, "put_event", lambda e, create=False: store["events"].__setitem__(e["id"], copy.deepcopy(e))
    )
    monkeypatch.setattr(repo, "delete_event", lambda eid: store["events"].pop(eid, None))
    monkeypatch.setattr(
        repo,
        "list_upcoming_events",
        lambda: copy.deepcopy([e for e in store["events"].values() if e["startsAt"] >= repo.now_iso()]),
    )
    return store
