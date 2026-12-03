"""Timezone-correct patient-day computation (plan §9 task 9 done-when: "today
view computes the day server-side in the patient timezone (unit-tested
zoneinfo date service)")."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.services.patient_day import (
    is_review_due,
    is_scheduled_on,
    patient_local_date,
    recent_days,
    resolve_timezone,
    weekday_index,
)


@pytest.mark.parametrize(
    ("instant", "zone", "expected"),
    [
        # 03:30 UTC is still the previous evening in New York (EST, UTC-5).
        (datetime(2026, 1, 15, 3, 30, tzinfo=UTC), "America/New_York", date(2026, 1, 14)),
        # …and already the next morning in Tokyo (UTC+9).
        (datetime(2026, 1, 14, 15, 30, tzinfo=UTC), "Asia/Tokyo", date(2026, 1, 15)),
        # Kiritimati is UTC+14: the earliest calendar day on Earth.
        (datetime(2026, 6, 1, 10, 30, tzinfo=UTC), "Pacific/Kiritimati", date(2026, 6, 2)),
        # Pago Pago is UTC-11.
        (datetime(2026, 6, 1, 10, 30, tzinfo=UTC), "Pacific/Pago_Pago", date(2026, 5, 31)),
        # Half-hour offset (India, UTC+5:30): 18:29 UTC = 23:59 IST, 18:30 = 00:00.
        (datetime(2026, 3, 1, 18, 29, tzinfo=UTC), "Asia/Kolkata", date(2026, 3, 1)),
        (datetime(2026, 3, 1, 18, 30, tzinfo=UTC), "Asia/Kolkata", date(2026, 3, 2)),
    ],
)
def test_patient_local_date_follows_the_patient_zone(
    instant: datetime, zone: str, expected: date
) -> None:
    assert patient_local_date(instant, zone) == expected


def test_midnight_boundary_moves_with_dst_in_spring() -> None:
    # US DST starts 2026-03-08 at 02:00 local: New York moves from UTC-5 to UTC-4.
    # Before the switch, local midnight is 05:00 UTC; after it, 04:00 UTC.
    zone = "America/New_York"
    assert patient_local_date(datetime(2026, 3, 8, 4, 59, tzinfo=UTC), zone) == date(2026, 3, 7)
    assert patient_local_date(datetime(2026, 3, 8, 5, 0, tzinfo=UTC), zone) == date(2026, 3, 8)
    # The following night uses the EDT offset: 03:59 UTC is still March 8.
    assert patient_local_date(datetime(2026, 3, 9, 3, 59, tzinfo=UTC), zone) == date(2026, 3, 8)
    assert patient_local_date(datetime(2026, 3, 9, 4, 0, tzinfo=UTC), zone) == date(2026, 3, 9)


def test_midnight_boundary_moves_with_dst_in_autumn() -> None:
    # US DST ends 2026-11-01 at 02:00 local: back from UTC-4 to UTC-5.
    zone = "America/New_York"
    assert patient_local_date(datetime(2026, 11, 1, 3, 59, tzinfo=UTC), zone) == date(2026, 10, 31)
    assert patient_local_date(datetime(2026, 11, 1, 4, 0, tzinfo=UTC), zone) == date(2026, 11, 1)
    # The repeated 01:00-02:00 hour still belongs to November 1.
    assert patient_local_date(datetime(2026, 11, 1, 6, 30, tzinfo=UTC), zone) == date(2026, 11, 1)
    assert patient_local_date(datetime(2026, 11, 2, 4, 59, tzinfo=UTC), zone) == date(2026, 11, 1)
    assert patient_local_date(datetime(2026, 11, 2, 5, 0, tzinfo=UTC), zone) == date(2026, 11, 2)


def test_southern_hemisphere_dst() -> None:
    # Sydney leaves DST on 2026-04-05 (UTC+11 → UTC+10).
    zone = "Australia/Sydney"
    assert patient_local_date(datetime(2026, 4, 4, 12, 59, tzinfo=UTC), zone) == date(2026, 4, 4)
    assert patient_local_date(datetime(2026, 4, 4, 13, 0, tzinfo=UTC), zone) == date(2026, 4, 5)
    assert patient_local_date(datetime(2026, 4, 5, 13, 59, tzinfo=UTC), zone) == date(2026, 4, 5)
    assert patient_local_date(datetime(2026, 4, 5, 14, 0, tzinfo=UTC), zone) == date(2026, 4, 6)


def test_any_aware_instant_is_accepted() -> None:
    # The same instant expressed with a non-UTC offset gives the same day.
    instant = datetime(2026, 1, 15, 3, 30, tzinfo=UTC)
    shifted = instant.astimezone(timezone(timedelta(hours=7)))
    assert patient_local_date(shifted, "America/New_York") == patient_local_date(
        instant, "America/New_York"
    )


def test_naive_instant_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        patient_local_date(datetime(2026, 1, 15, 3, 30), "UTC")


@pytest.mark.parametrize("name", [None, "", "Not/AZone", "../etc/passwd"])
def test_unknown_zone_falls_back_to_utc(name: str | None) -> None:
    assert resolve_timezone(name).key == "UTC"
    assert patient_local_date(datetime(2026, 1, 15, 23, 30, tzinfo=UTC), name) == date(
        2026, 1, 15
    )


def test_weekday_index_is_monday_zero() -> None:
    assert weekday_index(date(2026, 11, 30)) == 0  # Monday
    assert weekday_index(date(2026, 12, 6)) == 6  # Sunday


def test_schedule_uses_the_patient_local_weekday() -> None:
    # 2026-12-07 02:00 UTC is Sunday evening in New York but Monday in UTC.
    instant = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)
    local = patient_local_date(instant, "America/New_York")
    assert is_scheduled_on([6], local)
    assert not is_scheduled_on([0], local)
    assert is_scheduled_on([0], patient_local_date(instant, "UTC"))


def test_review_due_on_and_after_the_review_date() -> None:
    today = date(2026, 12, 3)
    assert not is_review_due(None, today)
    assert not is_review_due(date(2026, 12, 4), today)
    assert is_review_due(date(2026, 12, 3), today)
    assert is_review_due(date(2026, 11, 1), today)


def test_recent_days_window_is_oldest_first_and_ends_today() -> None:
    days = recent_days(date(2026, 3, 2), 4)
    assert days == [date(2026, 2, 27), date(2026, 2, 28), date(2026, 3, 1), date(2026, 3, 2)]
    assert recent_days(date(2026, 3, 2), 0) == []
