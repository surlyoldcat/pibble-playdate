import os
from typing import Any

import boto3

_client: Any = None


class UserExistsError(Exception):
    pass


def client() -> Any:
    global _client
    if _client is None:
        _client = boto3.client("cognito-idp")
    return _client


# Cognito emails the user a temporary password; they must choose a new one on first sign-in.
def create_user(email: str) -> str:
    idp = client()
    try:
        user = idp.admin_create_user(
            UserPoolId=os.environ["USER_POOL_ID"],
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
            ],
            DesiredDeliveryMediums=["EMAIL"],
        )["User"]
    except idp.exceptions.UsernameExistsException as e:
        raise UserExistsError(email) from e
    return next(a["Value"] for a in user["Attributes"] if a["Name"] == "sub")
