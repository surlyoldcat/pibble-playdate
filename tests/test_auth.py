from playdate.auth import get_caller
from tests.conftest import Store, claims_context


def test_known_user_from_claims(db: Store) -> None:
    assert get_caller({"requestContext": claims_context("wrangler")})["level"] == "wrangler"


def test_payload_v2_claims_location(db: Store) -> None:
    event = {"requestContext": {"authorizer": {"jwt": {"claims": {"sub": "admin"}}}}}
    assert get_caller(event)["userId"] == "admin"


def test_missing_claims(db: Store) -> None:
    assert get_caller({}) is None
    assert get_caller({"requestContext": {}}) is None
    assert get_caller({"requestContext": {"authorizer": {"claims": {}}}}) is None
    assert get_caller({"headers": {"X-User-Id": "admin"}}) is None


def test_level_is_read_from_record(db: Store) -> None:
    db["users"]["lead"]["level"] = "none"
    assert get_caller({"requestContext": claims_context("lead")})["level"] == "none"


def test_first_call_creates_profile_and_uses_invite(db: Store) -> None:
    db["invites"]["pat@example.com"] = {"email": "pat@example.com"}
    user = get_caller({"requestContext": claims_context("sub-123", "Pat@Example.com")})
    assert user["userId"] == "sub-123" and user["email"] == "pat@example.com"
    assert user["displayName"] == "pat" and user["level"] == "none" and user["isAdmin"] is False
    assert db["users"]["sub-123"]["addedAt"]
    assert db["invites"]["pat@example.com"]["usedAt"]


def test_first_call_without_invite_still_creates_profile(db: Store) -> None:
    user = get_caller({"requestContext": claims_context("sub-456", "seeded@example.com")})
    assert user["level"] == "none" and "sub-456" in db["users"]
