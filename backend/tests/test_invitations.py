"""Invitation domain-logic unit tests (plan §9 task 4 done-when: invitation
consumption enforces single-use + 7-day expiry — pure functions, no DB)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.services.invitations import (
    INVITATION_TTL,
    InvitationNotValidError,
    build_invitation_link,
    invitation_expiry,
    new_invitation_token,
    validate_invitation,
)

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


def test_invitation_ttl_is_seven_days() -> None:
    assert timedelta(days=7) == INVITATION_TTL


def test_invitation_expiry_is_seven_days_out() -> None:
    assert invitation_expiry(NOW) == NOW + timedelta(days=7)


def test_new_invitation_token_returns_token_and_hash() -> None:
    token, token_hash = new_invitation_token()
    assert token != token_hash
    assert len(token) >= 32
    assert len(token_hash) == 64


@pytest.mark.parametrize("base", ["http://localhost:3000", "http://localhost:3000/"])
def test_build_invitation_link_normalizes_trailing_slash(base: str) -> None:
    assert build_invitation_link(base, "tok123") == "http://localhost:3000/invite/tok123"


def test_validate_accepts_fresh_unconsumed() -> None:
    validate_invitation(
        token_hash_exists=True,
        expires_at=NOW + timedelta(days=1),
        consumed_at=None,
        now=NOW,
    )


def test_validate_rejects_unknown_token() -> None:
    with pytest.raises(InvitationNotValidError) as excinfo:
        validate_invitation(
            token_hash_exists=False,
            expires_at=NOW + timedelta(days=1),
            consumed_at=None,
            now=NOW,
        )
    assert excinfo.value.reason == "not_found"


def test_validate_rejects_consumed_single_use() -> None:
    with pytest.raises(InvitationNotValidError) as excinfo:
        validate_invitation(
            token_hash_exists=True,
            expires_at=NOW + timedelta(days=1),
            consumed_at=NOW - timedelta(minutes=1),
            now=NOW,
        )
    assert excinfo.value.reason == "already_used"


def test_validate_rejects_expired_after_seven_days() -> None:
    with pytest.raises(InvitationNotValidError) as excinfo:
        validate_invitation(
            token_hash_exists=True,
            expires_at=NOW,
            consumed_at=None,
            now=NOW,
        )
    assert excinfo.value.reason == "expired"


def test_validate_boundary_expiry_exact_7_days() -> None:
    issued = NOW - timedelta(days=7)
    with pytest.raises(InvitationNotValidError):
        validate_invitation(
            token_hash_exists=True,
            expires_at=issued + INVITATION_TTL,  # exactly now
            consumed_at=None,
            now=NOW,
        )
