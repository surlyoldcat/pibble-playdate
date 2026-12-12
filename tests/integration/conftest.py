import json
import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import boto3
import pytest
from moto import mock_aws

from playdate import cognito, repo
from playdate.router import lambda_handler
from tests.cognito_users import CognitoUsers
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


@pytest.fixture(scope="session")
def remote_users() -> Iterator[CognitoUsers]:
    users = CognitoUsers("pd-itest")
    try:
        for user_id, (name, level, is_admin) in USERS.items():
            users.create(user_id, name, level, is_admin)
        yield users
    finally:
        users.delete_all()


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[ApiCall]:
    if API_URL:
        yield from _remote_api(request.getfixturevalue("remote_users"))
        return
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    monkeypatch.setenv("TABLE_NAME", "playdate")
    monkeypatch.setattr(repo, "_table", None)
    monkeypatch.setattr(cognito, "_client", None)
    with mock_aws():
        create_table()
        pool = boto3.client("cognito-idp").create_user_pool(
            PoolName="playdate", UsernameAttributes=["email"]
        )
        monkeypatch.setenv("USER_POOL_ID", pool["UserPool"]["Id"])
        seed_users()
        yield local_call
    monkeypatch.setattr(repo, "_table", None)
    monkeypatch.setattr(cognito, "_client", None)


# Remote runs share throwaway Cognito users across tests, reset their profiles before each test,
# and delete the events each test creates.
def _remote_api(users: CognitoUsers) -> Iterator[ApiCall]:
    users.reset_profiles()
    created = []

    def call(method: str, path: str, user: str | None = None, body: Any = None) -> tuple[int, Any]:
        status, resp = users.call(API_URL, method, path, user, body)
        if method == "POST" and path == "/events" and status == 201:
            created.append(resp["id"])
        return status, resp

    yield call
    for event_id in created:
        call("DELETE", f"/events/{event_id}", "admin")
