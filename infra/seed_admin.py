import argparse
import os

import boto3

from seeding import create_user, find_user_sub, profile_item, stack_output


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Make a PlayDate admin. Creates the Cognito user if needed "
        "(Cognito emails a temporary password) and sets isAdmin on the profile."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--level", choices=["none", "wrangler", "lead"], default="none")
    parser.add_argument("--table", default=os.environ.get("TABLE_NAME", "playdate"))
    parser.add_argument("--user-pool-id", default=os.environ.get("USER_POOL_ID"))
    args = parser.parse_args()

    email = args.email.strip().lower()
    pool_id = args.user_pool_id or stack_output("UserPoolId")
    sub = find_user_sub(pool_id, email)
    if sub:
        print(f"Cognito user exists: {email}")
    else:
        sub = create_user(pool_id, email, send_invite=True)
        print(f"Created Cognito user {email}; Cognito has emailed a temporary password")

    table = boto3.resource("dynamodb").Table(args.table)
    item = table.get_item(Key={"PK": f"USER#{sub}", "SK": "PROFILE"}).get("Item")
    if item:
        table.update_item(
            Key={"PK": f"USER#{sub}", "SK": "PROFILE"},
            UpdateExpression="SET isAdmin = :t",
            ExpressionAttributeValues={":t": True},
        )
        print(f"Set isAdmin on existing profile USER#{sub}")
    else:
        table.put_item(Item=profile_item(sub, args.display_name, email, args.level, True))
        print(f"Created admin profile USER#{sub} (level {args.level})")


if __name__ == "__main__":
    main()
