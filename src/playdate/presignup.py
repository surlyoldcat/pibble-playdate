from typing import Any

from playdate import repo
from playdate.handlers.invites import normalize_email
from playdate.types import Item


class NotInvitedError(Exception):
    pass


# Cognito pre sign-up trigger. Raising rejects the sign-up; the message is shown on the hosted login page.
def lambda_handler(event: Item, context: Any) -> Item:
    if event["triggerSource"] == "PreSignUp_AdminCreateUser":
        return event
    email = normalize_email(event["request"]["userAttributes"].get("email", ""))
    invite = repo.get_invite(email) if email else None
    if invite is None or invite.get("usedAt"):
        raise NotInvitedError(
            "This email address has not been invited. "
            "If you were emailed a temporary password, use Sign in instead"
        )
    return event
