"""Password and token primitives for backend session auth (plan §7).

- Passwords: argon2 (argon2-cffi).
- Session tokens: opaque 256-bit urlsafe secrets; only their SHA-256 digest is
  stored (the token itself lives solely in the httpOnly cookie).
- IP / user-agent: stored as salted SHA-256 digests (PII minimization) — the
  salt is the SESSION_SECRET, so hashes are not globally joinable.
"""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Reuse one hasher instance (it caches its parameters and its salt generator).
_argon2 = PasswordHasher()


def hash_password(password: str) -> str:
    return _argon2.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _argon2.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        # Malformed/legacy hash strings must never crash the login path.
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """SHA-256 digest of the opaque token (high-entropy input, so a fast
    unsalted hash is appropriate — unlike passwords, it is never brute-forced
    from the stored value)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_invitation_token() -> str:
    return secrets.token_urlsafe(32)


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_ip(ip: str, salt: str) -> str:
    return hmac.new(salt.encode("utf-8"), ip.encode("utf-8"), hashlib.sha256).hexdigest()


def hash_user_agent(user_agent: str, salt: str) -> str:
    return hmac.new(
        salt.encode("utf-8"), user_agent.encode("utf-8"), hashlib.sha256
    ).hexdigest()
