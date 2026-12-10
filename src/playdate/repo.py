import os
from datetime import UTC, datetime
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from playdate.types import Item

_table: Any = None
KEY_ATTRS = ("PK", "SK", "GSI1PK", "GSI1SK")


def table() -> Any:
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _strip(item: Item) -> Item:
    return {k: v for k, v in item.items() if k not in KEY_ATTRS}


def _event_from_item(item: Item) -> Item:
    event = _strip(item)
    event["id"] = event.pop("eventId")
    return event


def get_user(user_id: str) -> Item | None:
    item = table().get_item(Key={"PK": f"USER#{user_id}", "SK": "PROFILE"}).get("Item")
    return _strip(item) if item else None


def put_user(user: Item) -> None:
    item = {
        **user,
        "PK": f"USER#{user['userId']}",
        "SK": "PROFILE",
        "GSI1PK": "USERS",
        "GSI1SK": f"{user['displayName']}#{user['userId']}",
    }
    table().put_item(Item=item)


def list_users() -> list[Item]:
    resp = table().query(
        IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("USERS")
    )
    return [_strip(i) for i in resp["Items"]]


def get_event(event_id: str) -> Item | None:
    item = table().get_item(Key={"PK": f"EVENT#{event_id}", "SK": "EVENT"}).get("Item")
    return _event_from_item(item) if item else None


def put_event(event: Item, create: bool = False) -> None:
    item = {k: v for k, v in event.items() if k != "id"}
    item.update(
        {
            "PK": f"EVENT#{event['id']}",
            "SK": "EVENT",
            "GSI1PK": "EVENTS",
            "GSI1SK": f"{event['startsAt']}#{event['id']}",
            "eventId": event["id"],
        }
    )
    kwargs = {"ConditionExpression": "attribute_not_exists(PK)"} if create else {}
    table().put_item(Item=item, **kwargs)


def delete_event(event_id: str) -> None:
    table().delete_item(Key={"PK": f"EVENT#{event_id}", "SK": "EVENT"})


def list_upcoming_events() -> list[Item]:
    resp = table().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq("EVENTS") & Key("GSI1SK").gte(now_iso()),
    )
    return [_event_from_item(i) for i in resp["Items"]]


def _invite_key(email: str) -> Item:
    return {"PK": f"INVITE#{email}", "SK": "INVITE"}


def get_invite(email: str) -> Item | None:
    item = table().get_item(Key=_invite_key(email)).get("Item")
    return _strip(item) if item else None


def create_invite(invite: Item) -> None:
    item = {
        **invite,
        **_invite_key(invite["email"]),
        "GSI1PK": "INVITES",
        "GSI1SK": invite["email"],
    }
    table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")


def list_invites() -> list[Item]:
    resp = table().query(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("INVITES"))
    return [_strip(i) for i in resp["Items"]]


def delete_invite(email: str) -> None:
    table().delete_item(Key=_invite_key(email))


def mark_invite_used(email: str) -> None:
    try:
        table().update_item(
            Key=_invite_key(email),
            UpdateExpression="SET usedAt = :now",
            ConditionExpression="attribute_exists(PK) AND attribute_not_exists(usedAt)",
            ExpressionAttributeValues={":now": now_iso()},
        )
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
