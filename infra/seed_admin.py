import argparse
import os
from datetime import UTC, datetime

import boto3


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the initial PlayDate admin user.")
    parser.add_argument("--table", default=os.environ.get("TABLE_NAME", "playdate"))
    parser.add_argument("--user-id", default="admin")
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    item = {
        "PK": f"USER#{args.user_id}",
        "SK": "PROFILE",
        "GSI1PK": "USERS",
        "GSI1SK": f"{args.display_name}#{args.user_id}",
        "userId": args.user_id,
        "displayName": args.display_name,
        "email": args.email,
        "addedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "level": "none",
        "isAdmin": True,
    }
    boto3.resource("dynamodb").Table(args.table).put_item(Item=item)
    print(f"Seeded {item['PK']} in {args.table}")


if __name__ == "__main__":
    main()
