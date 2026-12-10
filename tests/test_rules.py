import pytest

from playdate.rules import can_join, compute_status


def people(*levels: str) -> list[dict[str, str]]:
    return [{"userId": str(i), "displayName": str(i), "level": lv} for i, lv in enumerate(levels)]


@pytest.mark.parametrize(
    "levels, expected",
    [
        ((), "unconfirmed"),
        (("lead",), "unconfirmed"),
        (("lead", "wrangler"), "unconfirmed"),
        (("wrangler", "wrangler", "wrangler"), "unconfirmed"),
        (("wrangler", "wrangler", "lead"), "confirmed"),
        (("lead", "lead", "lead"), "confirmed"),
        (("lead", "wrangler", "wrangler", "wrangler"), "confirmed"),
    ],
)
def test_compute_status(levels: tuple[str, ...], expected: str) -> None:
    assert compute_status(people(*levels)) == expected


@pytest.mark.parametrize("level, expected", [("none", False), ("wrangler", True), ("lead", True)])
def test_can_join(level: str, expected: bool) -> None:
    assert can_join(level) is expected
