import argparse
import os
from datetime import UTC, datetime

import boto3
from botocore.exceptions import ClientError

TEST_USERS = [
    ("alex", "Alex Rivera", "lead"),
    ("priya", "Priya Patel", "lead"),
    ("sam", "Sam Chen", "wrangler"),
    ("jordan", "Jordan Lee", "wrangler"),
    ("casey", "Casey Brooks", "none"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PlayDate test users (existing users are left alone).")
    parser.add_argument("--table", default=os.environ.get("TABLE_NAME", "playdate"))
    args = parser.parse_args()

    table = boto3.resource("dynamodb").Table(args.table)
    added_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for user_id, display_name, level in TEST_USERS:
        item = {
            "PK": f"USER#{user_id}",
            "SK": "PROFILE",
            "GSI1PK": "USERS",
            "GSI1SK": f"{display_name}#{user_id}",
            "userId": user_id,
            "displayName": display_name,
            "email": f"{user_id}@example.com",
            "addedAt": added_at,
            "level": level,
            "isAdmin": False,
        }
        try:
            table.put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
            print(f"Added {user_id} ({level})")
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            print(f"Skipped {user_id} (already exists)")


if __name__ == "__main__":
    main()
