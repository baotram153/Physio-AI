from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import UuidPrimaryKeyMixin


class RateLimitAttempt(Base, UuidPrimaryKeyMixin):
    """One row per failed rate-limited action (currently: login).

    Backs the Postgres-based rate limiter (plan §7: deliberately no Redis).
    Rows are transient, not audit — they are pruned by `clear_failed_attempts`
    on success and may be deleted opportunistically.
    """

    __tablename__ = "rate_limit_attempts"

    key: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
