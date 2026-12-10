import argparse
import os

import boto3

from seeding import create_user, find_user_sub, profile_item, stack_output

TEST_USERS = [
    ("alex", "Alex Rivera", "lead"),
    ("priya", "Priya Patel", "lead"),
    ("sam", "Sam Chen", "wrangler"),
    ("jordan", "Jordan Lee", "wrangler"),
    ("casey", "Casey Brooks", "none"),
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed PlayDate demo users (Cognito + profile) for trying out the UI. "
        "Existing users are left alone. Sign in as pd-demo-<name>@example.com."
    )
    parser.add_argument("--table", default=os.environ.get("TABLE_NAME", "playdate"))
    parser.add_argument("--user-pool-id", default=os.environ.get("USER_POOL_ID"))
    parser.add_argument("--password", default=os.environ.get("PLAYDATE_DEMO_PASSWORD"))
    args = parser.parse_args()
    if not args.password:
        parser.error("set PLAYDATE_DEMO_PASSWORD (e.g. in .env) or pass --password")

    pool_id = args.user_pool_id or stack_output("UserPoolId")
    table = boto3.resource("dynamodb").Table(args.table)
    for name, display_name, level in TEST_USERS:
        email = f"pd-demo-{name}@example.com"
        if find_user_sub(pool_id, email):
            print(f"Skipped {email} (already exists)")
            continue
        sub = create_user(pool_id, email, send_invite=False, password=args.password)
        table.put_item(Item=profile_item(sub, display_name, email, level, False))
        print(f"Added {email} ({level})")


if __name__ == "__main__":
    main()
