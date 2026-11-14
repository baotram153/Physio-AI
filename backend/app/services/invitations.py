"""Pure invitation domain logic (plan §3, §7 — unit-tested, no DB/FastAPI).

- Tokens are opaque 256-bit urlsafe secrets; only the SHA-256 digest is stored.
- Invitations are single-use with a 7-day TTL; expiry and consumption are
  surfaced to the issuer, and links are built from PUBLIC_APP_URL.
"""

from datetime import UTC, datetime, timedelta

from app.core.security import generate_invitation_token, hash_invitation_token

INVITATION_TTL = timedelta(days=7)


class InvitationNotValidError(Exception):
    """Raised when a token cannot be consumed (unknown/expired/used)."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


def invitation_expiry(now: datetime | None = None) -> datetime:
    return (now or datetime.now(UTC)) + INVITATION_TTL


def new_invitation_token() -> tuple[str, str]:
    """Returns (raw_token, token_hash) — the raw token is embedded in the link,
    the hash is what gets stored."""
    token = generate_invitation_token()
    return token, hash_invitation_token(token)


def build_invitation_link(public_app_url: str, token: str) -> str:
    base = public_app_url.rstrip("/")
    return f"{base}/invite/{token}"


def validate_invitation(
    *,
    token_hash_exists: bool,
    expires_at: datetime,
    consumed_at: datetime | None,
    now: datetime | None = None,
) -> None:
    """Raise InvitationNotValidError unless the invitation is consumable.

    Pure function over the fields that matter so the endpoint stays thin and
    the rules stay unit-testable.
    """
    if not token_hash_exists:
        raise InvitationNotValidError("not_found")
    if consumed_at is not None:
        raise InvitationNotValidError("already_used")
    if (now or datetime.now(UTC)) >= expires_at:
        raise InvitationNotValidError("expired")
