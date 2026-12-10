import pytest

from playdate import presignup
from tests.conftest import Store
from tests.test_router import call


def test_invites_admin_only(db: Store) -> None:
    assert call("GET", "/invites", "lead")[0] == 403
    assert call("POST", "/invites", "lead", {"email": "a@b.co"})[0] == 403
    assert call("DELETE", "/invites/a@b.co", "lead")[0] == 403


def test_create_list_delete_invite(db: Store) -> None:
    status, invite = call("POST", "/invites", "admin", {"email": "  Pat@Example.COM "})
    assert status == 201
    assert (
        invite["email"] == "pat@example.com"
        and invite["invitedBy"] == "admin"
        and "invitedAt" in invite
    )
    assert call("POST", "/invites", "admin", {"email": "pat@example.com"})[0] == 409
    assert [i["email"] for i in call("GET", "/invites", "admin")[1]] == ["pat@example.com"]
    assert call("DELETE", "/invites/Pat%40example.com", "admin")[0] == 204
    assert call("GET", "/invites", "admin")[1] == []
    assert call("DELETE", "/invites/pat@example.com", "admin")[0] == 404


def test_create_invite_validation(db: Store) -> None:
    for body in ({}, {"email": "nope"}, {"email": 5}, {"email": "a@b.co", "x": 1}, ["a@b.co"]):
        assert call("POST", "/invites", "admin", body)[0] == 400


def test_used_invite_cannot_be_deleted(db: Store) -> None:
    db["invites"]["pat@example.com"] = {
        "email": "pat@example.com",
        "usedAt": "2026-01-01T00:00:00Z",
    }
    assert call("DELETE", "/invites/pat@example.com", "admin")[0] == 409


def sign_up_event(email: str | None, source: str = "PreSignUp_SignUp") -> dict:
    attrs = {"email": email} if email else {}
    return {"triggerSource": source, "request": {"userAttributes": attrs}, "response": {}}


def test_pre_sign_up_allows_invited_email(db: Store) -> None:
    db["invites"]["pat@example.com"] = {"email": "pat@example.com"}
    event = sign_up_event("Pat@Example.com")
    assert presignup.lambda_handler(event, None) is event


@pytest.mark.parametrize("email", [None, "stranger@example.com", "used@example.com"])
def test_pre_sign_up_rejects(db: Store, email: str | None) -> None:
    db["invites"]["used@example.com"] = {
        "email": "used@example.com",
        "usedAt": "2026-01-01T00:00:00Z",
    }
    with pytest.raises(presignup.NotInvitedError, match="not been invited"):
        presignup.lambda_handler(sign_up_event(email), None)


def test_pre_sign_up_allows_admin_create_user(db: Store) -> None:
    event = sign_up_event("stranger@example.com", "PreSignUp_AdminCreateUser")
    assert presignup.lambda_handler(event, None) is event
