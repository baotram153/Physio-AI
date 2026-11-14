"""Security primitive tests (plan §10: auth primitives, no DB)."""

from app.core.security import (
    generate_session_token,
    hash_invitation_token,
    hash_ip,
    hash_password,
    hash_session_token,
    hash_user_agent,
    verify_password,
)


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("Demo1234!")
    assert hashed != "Demo1234!"
    assert verify_password("Demo1234!", hashed)
    assert not verify_password("wrong", hashed)


def test_verify_password_tolerates_malformed_hash() -> None:
    # A corrupt/legacy hash string must fail closed, never crash.
    assert not verify_password("whatever", "not-a-hash")
    assert not verify_password("whatever", "")


def test_session_tokens_are_unique_and_hashed() -> None:
    token = generate_session_token()
    other = generate_session_token()
    assert token != other
    assert hash_session_token(token) != token
    assert len(hash_session_token(token)) == 64


def test_invitation_token_hash_matches_session_hashing() -> None:
    # Same construction, kept separate so the two lifecycles can diverge.
    assert hash_invitation_token("abc") == hash_session_token("abc")


def test_ip_and_ua_hashes_are_salted_and_stable() -> None:
    digest = hash_ip("203.0.113.7", "salt")
    assert digest == hash_ip("203.0.113.7", "salt")
    assert digest != hash_ip("203.0.113.7", "other-salt")
    assert digest != hash_ip("198.51.100.9", "salt")
    ua = hash_user_agent("Mozilla/5.0", "salt")
    assert ua != hash_user_agent("Mozilla/5.0", "other")
    assert ua != digest  # not trivially cross-comparable
