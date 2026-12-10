from datetime import UTC, datetime
from typing import Any

import boto3

STACK_NAME = "PlayDateStack"


def stack_output(key: str) -> str:
    stack = boto3.client("cloudformation").describe_stacks(StackName=STACK_NAME)["Stacks"][0]
    return next(o["OutputValue"] for o in stack["Outputs"] if o["OutputKey"] == key)


def find_user_sub(pool_id: str, email: str) -> str | None:
    users = boto3.client("cognito-idp").list_users(
        UserPoolId=pool_id, Filter=f'email = "{email}"', Limit=1
    )["Users"]
    if not users:
        return None
    return next(a["Value"] for a in users[0]["Attributes"] if a["Name"] == "sub")


# send_invite=True has Cognito email a temporary password; otherwise the email is suppressed
# and the password is set permanently.
def create_user(pool_id: str, email: str, send_invite: bool, password: str | None = None) -> str:
    idp = boto3.client("cognito-idp")
    kwargs: dict[str, Any] = {} if send_invite else {"MessageAction": "SUPPRESS"}
    user = idp.admin_create_user(
        UserPoolId=pool_id,
        Username=email,
        UserAttributes=[
            {"Name": "email", "Value": email},
            {"Name": "email_verified", "Value": "true"},
        ],
        DesiredDeliveryMediums=["EMAIL"],
        **kwargs,
    )["User"]
    if password:
        idp.admin_set_user_password(
            UserPoolId=pool_id, Username=email, Password=password, Permanent=True
        )
    return next(a["Value"] for a in user["Attributes"] if a["Name"] == "sub")


def profile_item(sub: str, display_name: str, email: str, level: str, is_admin: bool) -> dict[str, Any]:
    return {
        "PK": f"USER#{sub}",
        "SK": "PROFILE",
        "GSI1PK": "USERS",
        "GSI1SK": f"{display_name}#{sub}",
        "userId": sub,
        "displayName": display_name,
        "email": email,
        "addedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "level": level,
        "isAdmin": is_admin,
    }
