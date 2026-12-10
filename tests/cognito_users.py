import json
import os
import re
import secrets
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

import boto3

from playdate import repo

STACK_NAME = "PlayDateStack"
EMAIL_DOMAIN = "example.com"


def stack_outputs() -> dict[str, str]:
    stack = boto3.client("cloudformation").describe_stacks(StackName=STACK_NAME)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}


@dataclass
class TestUser:
    key: str
    email: str
    password: str
    sub: str
    tokens: dict[str, Any]
    profile: dict[str, Any]


# Throwaway Cognito users plus profiles in the deployed table, for tests against the real stack.
# Tests refer to users by key ("admin", "sam"); paths and responses are translated to and from subs.
class CognitoUsers:
    def __init__(self, prefix: str) -> None:
        os.environ.setdefault("TABLE_NAME", "playdate")
        outputs = stack_outputs()
        self.pool_id = outputs["UserPoolId"]
        self.client_id = outputs["UserPoolClientId"]
        self.prefix = prefix
        self.idp = boto3.client("cognito-idp")
        self.users: dict[str, TestUser] = {}

    def create(self, key: str, display_name: str, level: str, is_admin: bool = False) -> TestUser:
        email = f"{self.prefix}-{key}@{EMAIL_DOMAIN}"
        self._delete_cognito_user(email)
        password = secrets.token_urlsafe(18) + "a1!"
        created = self.idp.admin_create_user(
            UserPoolId=self.pool_id,
            Username=email,
            MessageAction="SUPPRESS",
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
            ],
        )["User"]
        sub = next(a["Value"] for a in created["Attributes"] if a["Name"] == "sub")
        self.idp.admin_set_user_password(
            UserPoolId=self.pool_id, Username=email, Password=password, Permanent=True
        )
        auth = self.idp.admin_initiate_auth(
            UserPoolId=self.pool_id,
            ClientId=self.client_id,
            AuthFlow="ADMIN_USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": email, "PASSWORD": password},
        )["AuthenticationResult"]
        tokens = {
            "idToken": auth["IdToken"],
            "refreshToken": auth["RefreshToken"],
            "expiresAt": int((time.time() + auth["ExpiresIn"]) * 1000),
        }
        profile = {
            "userId": sub,
            "displayName": display_name,
            "email": email,
            "addedAt": repo.now_iso(),
            "level": level,
            "isAdmin": is_admin,
        }
        repo.put_user(profile)
        user = TestUser(key, email, password, sub, tokens, profile)
        self.users[key] = user
        return user

    def reset_profiles(self) -> None:
        for user in self.users.values():
            repo.put_user(user.profile)

    def delete_all(self) -> None:
        for user in self.users.values():
            self._delete_cognito_user(user.email)
            repo.table().delete_item(Key={"PK": f"USER#{user.sub}", "SK": "PROFILE"})
        self.users.clear()

    def _delete_cognito_user(self, email: str) -> None:
        try:
            self.idp.admin_delete_user(UserPoolId=self.pool_id, Username=email)
        except self.idp.exceptions.UserNotFoundException:
            pass

    def call(
        self, api_url: str, method: str, path: str, user: str | None = None, body: Any = None
    ) -> tuple[int, Any]:
        path = re.sub(
            r"/users/([^/]+)/",
            lambda m: f"/users/{self.users[m[1]].sub if m[1] in self.users else m[1]}/",
            path,
        )
        headers = {"Content-Type": "application/json"}
        if user:
            headers["Authorization"] = f"Bearer {self.users[user].tokens['idToken']}"
        req = urllib.request.Request(
            api_url.rstrip("/") + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        return status, self._to_keys(json.loads(raw)) if raw else None

    def _to_keys(self, data: Any) -> Any:
        by_sub = {u.sub: u.key for u in self.users.values()}
        if isinstance(data, list):
            return [self._to_keys(x) for x in data]
        if isinstance(data, dict):
            return {
                k: by_sub.get(v, v) if k == "userId" else self._to_keys(v) for k, v in data.items()
            }
        return data
