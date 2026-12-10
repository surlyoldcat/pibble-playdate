import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import boto3
import pytest
from moto import mock_aws

from playdate import repo
from playdate.router import lambda_handler
from tests.conftest import claims_context

API_URL = os.environ.get("PLAYDATE_API_URL")

ApiCall = Callable[..., tuple[int, Any]]

USERS = {
    "admin": ("Ada Admin", "lead", True),
    "lead1": ("Lee Lead", "lead", False),
    "lead2": ("Lou Lead", "lead", False),
    "lead3": ("Liv Lead", "lead", False),
    "wrangler1": ("Wes Wrangler", "wrangler", False),
    "wrangler2": ("Wil Wrangler", "wrangler", False),
    "wrangler3": ("Wyn Wrangler", "wrangler", False),
    "newbie": ("Nia Newbie", "none", False),
}


def iso(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_table() -> Any:
    return boto3.resource("dynamodb").create_table(
        TableName="playdate",
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )


def seed_users(skip: tuple[str, ...] = ()) -> None:
    for user_id, (name, level, is_admin) in USERS.items():
        if user_id in skip:
            continue
        repo.put_user(
            {
                "userId": user_id,
                "displayName": name,
                "email": f"{user_id}@example.com",
                "addedAt": "2026-01-01T00:00:00Z",
                "level": level,
                "isAdmin": is_admin,
            }
        )


def local_call(
    method: str, path: str, user: str | None = None, body: Any = None
) -> tuple[int, Any]:
    event = {
        "httpMethod": method,
        "path": path,
        "requestContext": claims_context(user),
        "body": json.dumps(body) if body is not None else None,
    }
    resp = lambda_handler(event, None)
    return resp["statusCode"], json.loads(resp["body"]) if resp["body"] else None


def remote_call(
    method: str, path: str, user: str | None = None, body: Any = None
) -> tuple[int, Any]:
    req = urllib.request.Request(
        API_URL.rstrip("/") + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"X-User-Id": user} if user else {})},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    return status, json.loads(raw) if raw else None


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[ApiCall]:
    if API_URL:
        yield from _remote_api()
        return
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    monkeypatch.setenv("TABLE_NAME", "playdate")
    monkeypatch.setattr(repo, "_table", None)
    with mock_aws():
        create_table()
        seed_users()
        yield local_call
    monkeypatch.setattr(repo, "_table", None)


def _remote_api() -> Iterator[ApiCall]:
    # Remote runs keep the real admin user, reset the other test users, and delete everything they create.
    assert repo.get_user("admin"), "Seed the admin user first (infra/seed_admin.py)"
    seed_users(skip=("admin",))
    created = []

    def call(
        method: str, path: str, user: str | None = None, body: Any = None
    ) -> tuple[int, Any]:
        status, resp = remote_call(method, path, user, body)
        if method == "POST" and path == "/events" and status == 201:
            created.append(resp["id"])
        return status, resp

    yield call
    for event_id in created:
        remote_call("DELETE", f"/events/{event_id}", "admin")
    for user_id in USERS:
        if user_id != "admin":
            repo.table().delete_item(Key={"PK": f"USER#{user_id}", "SK": "PROFILE"})
