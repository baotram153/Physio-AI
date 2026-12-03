"""Patient-local calendar logic (plan §3 Feedback, §5 "Timezone", §9 task 9).

The Today view and every Feedback `date` are computed here, server-side, in
the patient's profile timezone with stdlib `zoneinfo` (DST-correct) — the
client clock is never authoritative, so log dates can't be tampered with.

Pure functions only: no FastAPI, no DB. The caller passes the current UTC
instant explicitly, which is what keeps this unit-testable.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FALLBACK_TIMEZONE = "UTC"


def resolve_timezone(name: str | None) -> ZoneInfo:
    """The patient's zone; an unknown or empty name falls back to UTC rather
    than failing the patient's Today view (the onboarding save already
    rejects unknown names, so this only guards legacy/corrupt rows)."""
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return ZoneInfo(FALLBACK_TIMEZONE)


def patient_local_date(now_utc: datetime, timezone_name: str | None) -> date:
    """The patient's calendar day at the instant `now_utc`.

    `now_utc` must be timezone-aware; a naive value is rejected rather than
    silently interpreted in the server's local zone.
    """
    if now_utc.tzinfo is None or now_utc.utcoffset() is None:
        raise ValueError("now_utc must be timezone-aware")
    return now_utc.astimezone(resolve_timezone(timezone_name)).date()


def weekday_index(day: date) -> int:
    """The plan's weekly model index: 0 = Monday … 6 = Sunday (matches
    PlanItem.schedule_days and Python's `date.weekday()`)."""
    return day.weekday()


def is_scheduled_on(schedule_days: Iterable[int], day: date) -> bool:
    return weekday_index(day) in set(schedule_days)


def is_review_due(review_date: date | None, today: date) -> bool:
    """Plans never auto-expire (plan §5): a passed review date only raises
    the "time to check in" banner and the clinician's needs-review flag."""
    return review_date is not None and review_date <= today


def recent_days(today: date, count: int) -> list[date]:
    """The `count` patient-local days ending at (and including) `today`,
    oldest first — the History heat-strip window."""
    if count < 1:
        return []
    return [today - timedelta(days=offset) for offset in range(count - 1, -1, -1)]


def utc_now() -> datetime:
    """The current instant. Isolated so DB-level tests can pin the clock."""
    return datetime.now(UTC)
