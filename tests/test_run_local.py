from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from scripts.run_local import _resolve_scheduled_issue


def test_delayed_wednesday_run_keeps_wednesday_issue_slot():
    local_now = datetime(
        2026, 12, 10, 0, 56,
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    send_day, issue_date = _resolve_scheduled_issue(
        local_now,
        "wednesday",
        dry_run=False,
    )

    assert send_day == "wednesday"
    assert issue_date == date(2026, 12, 9)


def test_delayed_monday_run_keeps_monday_issue_slot():
    local_now = datetime(
        2026, 12, 8, 0, 30,
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    send_day, issue_date = _resolve_scheduled_issue(
        local_now,
        "monday",
        dry_run=False,
    )

    assert send_day == "monday"
    assert issue_date == date(2026, 12, 7)


def test_old_schedule_event_is_rejected_instead_of_mapped_to_a_new_issue():
    local_now = datetime(
        2026, 12, 11, 0, 30,
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    with pytest.raises(RuntimeError, match="arrived 2 calendar days late"):
        _resolve_scheduled_issue(
            local_now,
            "wednesday",
            dry_run=False,
        )


def test_live_run_requires_schedule_day_from_github():
    local_now = datetime(
        2026, 12, 10, 0, 30,
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    with pytest.raises(RuntimeError, match="NEWSLETTER_SCHEDULE_DAY"):
        _resolve_scheduled_issue(
            local_now,
            "",
            dry_run=False,
        )


def test_dry_run_does_not_require_github_schedule_day():
    local_now = datetime(
        2026, 12, 10, 0, 30,
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    send_day, issue_date = _resolve_scheduled_issue(
        local_now,
        "",
        dry_run=True,
    )

    assert send_day == "thursday"
    assert issue_date == date(2026, 12, 10)
