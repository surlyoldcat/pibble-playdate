import logging
import os
import smtplib
import ssl
from contextlib import suppress
from datetime import datetime
from email.message import EmailMessage
from typing import Any
from zoneinfo import ZoneInfo

import boto3
from boto3.dynamodb.types import TypeDeserializer

from playdate import repo
from playdate.rules import can_join
from playdate.types import Item

SMTP_HOST = "smtp.mailbox.org"
SMTP_PORT = 465
PT = ZoneInfo("America/Los_Angeles")

Email = tuple[str, str, str]  # (to, subject, body)

_deserializer = TypeDeserializer()
log = logging.getLogger(__name__)
log.setLevel(logging.INFO)
_password: str | None = None


def smtp_password() -> str:
    global _password
    if _password is None:
        param = boto3.client("ssm").get_parameter(
            Name=os.environ["SMTP_PASSWORD_PARAM"], WithDecryption=True
        )
        _password = param["Parameter"]["Value"]
    return _password


def image(record: Item, key: str) -> Item | None:
    raw = record["dynamodb"].get(key)
    return {k: _deserializer.deserialize(v) for k, v in raw.items()} if raw else None


def describe(event: Item) -> str:
    when = datetime.fromisoformat(event["startsAt"]).astimezone(PT).strftime("%a %b %-d, %-I:%M %p PT")
    link = f"{os.environ['SITE_URL'].rstrip('/')}/#/event/{event['eventId']}"
    return f"{event['title']}\n{when}\n{event['location']}\n\n{link}\n"


def skipped(addr: str) -> bool:
    domains = {d.strip().lower() for d in os.environ.get("SKIP_EMAIL_DOMAINS", "").split(",") if d.strip()}
    return addr.rsplit("@", 1)[-1].lower() in domains


def participant_emails(event: Item) -> list[str]:
    users = (repo.get_user(p["userId"]) for p in event["participants"])
    return [u["email"] for u in users if u]


# Returns the emails one stream record should produce; empty for changes nobody is notified about.
def emails_for(record: Item) -> list[Email]:
    old, new = image(record, "OldImage"), image(record, "NewImage")
    event = new or old
    if event["startsAt"] <= repo.now_iso():
        return []

    if record["eventName"] == "INSERT":
        creator = repo.get_user(event.get("createdBy", ""))
        if creator and skipped(creator["email"]):
            return []  # created by a test user
        to = [u["email"] for u in repo.list_users() if can_join(u["level"])]
        subject = f"New date announced, please sign up: {event['title']}"
        intro = "A new play date has been announced. Please sign up if you can make it."
    elif record["eventName"] == "REMOVE":
        to = participant_emails(old)
        subject = f"Cancelled: {event['title']}"
        intro = "A play date you signed up for has been cancelled."
    elif old["status"] != new["status"]:
        to = participant_emails(new)
        if new["status"] == "confirmed":
            subject = f"Confirmed: {event['title']}"
            intro = "A play date you signed up for is now confirmed."
        else:
            subject = f"No longer confirmed: {event['title']}"
            intro = "A play date you signed up for is no longer confirmed. It needs more people or a lead."
    else:
        return []

    body = f"{intro}\n\n{describe(event)}"
    return [(addr, subject, body) for addr in to if addr and not skipped(addr)]


def send(smtp: smtplib.SMTP, to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["SMTP_FROM"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    smtp.send_message(msg)


# DynamoDB stream handler (filtered to EVENT# items). On a failure, the stream retries from that record.
def lambda_handler(stream_event: Item, context: Any) -> Item:
    records = stream_event["Records"]
    smtp: smtplib.SMTP | None = None
    try:
        for i, record in enumerate(records):
            try:
                emails = emails_for(record)
                if emails and smtp is None:
                    smtp = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=10)
                    smtp.login(os.environ["SMTP_USER"], smtp_password())
                for email in emails:
                    send(smtp, *email)
                log.info("%s %s: sent %d", record["eventName"], record["dynamodb"]["Keys"]["PK"]["S"], len(emails))
            except Exception:
                log.exception("Failed on record %d", i)
                return {"batchItemFailures": [{"itemIdentifier": record["dynamodb"]["SequenceNumber"]}]}
    finally:
        if smtp is not None:
            with suppress(smtplib.SMTPException, OSError):
                smtp.quit()
    return {"batchItemFailures": []}
