from playdate.auth import get_caller


def test_header_is_case_insensitive(db):
    assert get_caller({"headers": {"x-user-id": "admin"}})["userId"] == "admin"
    assert get_caller({"headers": {"X-USER-ID": "wrangler"}})["level"] == "wrangler"


def test_missing_header_or_headers(db):
    assert get_caller({"headers": {}}) is None
    assert get_caller({"headers": None}) is None
    assert get_caller({}) is None


def test_unknown_user(db):
    assert get_caller({"headers": {"X-User-Id": "nobody"}}) is None


def test_level_is_read_from_record(db):
    db["users"]["lead"]["level"] = "none"
    assert get_caller({"headers": {"X-User-Id": "lead"}})["level"] == "none"
