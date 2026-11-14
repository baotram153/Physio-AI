"""Postgres-backed login rate limiting (plan §7: no Redis).

A dedicated `rate_limit_attempts` table stores one row per failed attempt.
A key (e.g. `login:<email>:<ip_hash>`) is blocked once it accumulates
LOGIN_MAX_ATTEMPTS failures inside LOGIN_WINDOW; successful login clears the
key so an honest user is never left locked out.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rate_limit import RateLimitAttempt

LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW = timedelta(minutes=15)


def _now() -> datetime:
    return datetime.now(UTC)


async def is_rate_limited(session: AsyncSession, key: str) -> bool:
    threshold = _now() - LOGIN_WINDOW
    count = await session.scalar(
        select(func.count())
        .select_from(RateLimitAttempt)
        .where(RateLimitAttempt.key == key, RateLimitAttempt.occurred_at >= threshold)
    )
    return bool(count is not None and count >= LOGIN_MAX_ATTEMPTS)


async def record_failed_attempt(session: AsyncSession, key: str) -> None:
    session.add(RateLimitAttempt(key=key))


async def clear_failed_attempts(session: AsyncSession, key: str) -> None:
    await session.execute(delete(RateLimitAttempt).where(RateLimitAttempt.key == key))


def login_rate_limit_key(email: str, ip_hash: str | None) -> str:
    return f"login:{email.lower()}:{ip_hash or 'unknown'}"
