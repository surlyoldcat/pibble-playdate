from email.message import EmailMessage
from typing import Any, ClassVar

import pytest
from boto3.dynamodb.types import TypeSerializer

from playdate import notifier
from tests.conftest import FUTURE, PAST, Store

_serializer = TypeSerializer()


def item(starts_at: str = FUTURE, status: str = "unconfirmed", participants: tuple[str, ...] = ()) -> Store:
    return {
        "PK": "EVENT#e9",
        "SK": "EVENT",
        "eventId": "e9",
        "title": "Park day",
        "location": "Dog park",
        "startsAt": starts_at,
        "status": status,
        "participants": [{"userId": u, "displayName": u, "level": "lead"} for u in participants],
    }


def record(name: str, old: Store | None, new: Store | None, seq: str = "1") -> Store:
    data: Store = {"Keys": {"PK": {"S": "EVENT#e9"}, "SK": {"S": "EVENT"}}, "SequenceNumber": seq}
    for key, image in (("OldImage", old), ("NewImage", new)):
        if image is not None:
            data[key] = {k: _serializer.serialize(v) for k, v in image.items()}
    return {"eventName": name, "dynamodb": data}


class FakeSMTP:
    instances: ClassVar[list["FakeSMTP"]] = []
    fail_to: str | None = None

    def __init__(self, host: str, port: int, **kwargs: Any) -> None:
        self.sent: list[EmailMessage] = []
        self.login_args: tuple[str, str] | None = None
        self.closed = False
        FakeSMTP.instances.append(self)

    def login(self, user: str, password: str) -> None:
        self.login_args = (user, password)

    def send_message(self, msg: EmailMessage) -> None:
        if msg["To"] == FakeSMTP.fail_to:
            raise OSError("boom")
        self.sent.append(msg)

    def quit(self) -> None:
        self.closed = True


@pytest.fixture
def smtp(db: Store, monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.instances = []
    FakeSMTP.fail_to = None
    monkeypatch.setattr(notifier.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(notifier, "_password", "app-pw")
    monkeypatch.setenv("SMTP_USER", "sender@mail.test")
    monkeypatch.setenv("SMTP_FROM", "PlayDate <sender@mail.test>")
    monkeypatch.setenv("SITE_URL", "https://site.test/")
    monkeypatch.setenv("SKIP_EMAIL_DOMAINS", "skip.test")
    return FakeSMTP


def run(*records: Store) -> Store:
    return notifier.lambda_handler({"Records": list(records)}, None)


def sent(smtp: type[FakeSMTP]) -> list[EmailMessage]:
    return [m for s in smtp.instances for m in s.sent]


def test_new_event_emails_wranglers_and_leads(smtp: type[FakeSMTP]) -> None:
    assert run(record("INSERT", None, item())) == {"batchItemFailures": []}
    msgs = sent(smtp)
    assert sorted(m["To"] for m in msgs) == ["admin@example.com", "lead@example.com", "wrangler@example.com"]
    msg = msgs[0]
    assert msg["Subject"] == "New date announced, please sign up: Park day"
    assert msg["From"] == "PlayDate <sender@mail.test>"
    body = msg.get_content()
    assert "Dog park" in body and "https://site.test/#/event/e9" in body and "PT" in body
    assert smtp.instances[0].login_args == ("sender@mail.test", "app-pw")
    assert smtp.instances[0].closed


def test_confirmed_and_unconfirmed_email_participants(smtp: type[FakeSMTP]) -> None:
    before = item(participants=("lead", "wrangler"))
    after = item(status="confirmed", participants=("lead", "wrangler", "admin"))
    run(record("MODIFY", before, after))
    assert [(m["To"], m["Subject"]) for m in sent(smtp)] == [
        ("lead@example.com", "Confirmed: Park day"),
        ("wrangler@example.com", "Confirmed: Park day"),
        ("admin@example.com", "Confirmed: Park day"),
    ]

    smtp.instances.clear()
    run(record("MODIFY", after, item(participants=("lead", "wrangler"))))
    assert [m["To"] for m in sent(smtp)] == ["lead@example.com", "wrangler@example.com"]
    assert sent(smtp)[0]["Subject"] == "No longer confirmed: Park day"


def test_delete_emails_former_participants(smtp: type[FakeSMTP]) -> None:
    run(record("REMOVE", item(participants=("lead", "wrangler")), None))
    assert [(m["To"], m["Subject"]) for m in sent(smtp)] == [
        ("lead@example.com", "Cancelled: Park day"),
        ("wrangler@example.com", "Cancelled: Park day"),
    ]


def test_no_email_without_status_change_or_for_past_events(smtp: type[FakeSMTP]) -> None:
    run(
        record("MODIFY", item(participants=("lead",)), item(participants=("lead", "wrangler"))),
        record("INSERT", None, item(starts_at=PAST)),
        record("REMOVE", item(starts_at=PAST, participants=("lead",)), None),
    )
    assert smtp.instances == []


def test_new_event_by_test_user_sends_nothing(smtp: type[FakeSMTP], db: Store) -> None:
    db["users"]["admin"]["email"] = "admin@skip.test"
    run(record("INSERT", None, {**item(), "createdBy": "admin"}))
    assert smtp.instances == []


def test_skipped_domains_and_missing_users(smtp: type[FakeSMTP], db: Store) -> None:
    db["users"]["lead"]["email"] = "lead@Skip.Test"
    run(record("REMOVE", item(participants=("lead", "wrangler", "ghost")), None))
    assert [m["To"] for m in sent(smtp)] == ["wrangler@example.com"]


def test_failure_reports_that_record(smtp: type[FakeSMTP]) -> None:
    smtp.fail_to = "wrangler@example.com"
    result = run(
        record("REMOVE", item(participants=("lead",)), None, seq="1"),
        record("REMOVE", item(participants=("wrangler",)), None, seq="2"),
        record("REMOVE", item(participants=("admin",)), None, seq="3"),
    )
    assert result == {"batchItemFailures": [{"itemIdentifier": "2"}]}
    assert [m["To"] for m in sent(smtp)] == ["lead@example.com"]
    assert smtp.instances[0].closed
