import pytest

from playdate.rules import can_join, compute_status


def people(*levels):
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
def test_compute_status(levels, expected):
    assert compute_status(people(*levels)) == expected


@pytest.mark.parametrize("level, expected", [("none", False), ("wrangler", True), ("lead", True)])
def test_can_join(level, expected):
    assert can_join(level) is expected
