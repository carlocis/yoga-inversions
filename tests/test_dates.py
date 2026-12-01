"""The 7-day window, in Paris time."""

from datetime import date, datetime

import pytest

import main


def fake_now(day):
    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(day + "T23:00").replace(tzinfo=tz)
    return FakeDatetime


@pytest.mark.parametrize(
    "today, week, expected",
    [
        ("2026-12-06", "next", ("2026-12-07", "2026-12-13")),  # Sunday evening run -> next Mon-Sun
        ("2026-12-07", "next", ("2026-12-07", "2026-12-13")),  # late run on Monday -> same week
        ("2026-12-02", "next", ("2026-12-07", "2026-12-13")),  # Wednesday -> next Monday
        ("2026-12-01", "this", ("2026-11-30", "2026-12-06")),  # Tuesday -> this Mon-Sun
        ("2026-12-06", "this", ("2026-11-30", "2026-12-06")),  # Sunday -> this Mon-Sun
        ("2026-11-30", "this", ("2026-11-30", "2026-12-06")),  # Monday
    ],
)
def test_date_range(monkeypatch, today, week, expected):
    monkeypatch.setattr(main, "datetime", fake_now(today))
    start, end = main.date_range(week)
    assert (start, end) == tuple(date.fromisoformat(d) for d in expected)


def test_default_is_this_week(monkeypatch):
    monkeypatch.setattr(main, "datetime", fake_now("2026-12-01"))  # a Tuesday
    assert main.date_range() == (date(2026, 11, 30), date(2026, 12, 6))
