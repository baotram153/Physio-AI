"""Audit helper (plan §3, §7).

The service layer only ever INSERTs audit rows; this helper is that single
insertion path. It never updates or deletes (the DB-level REVOKE + trigger
guard backs this up). No PHI in the payload — log IDs and lengths, never
content.
"""

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_ip, hash_user_agent
from app.models import AuditLog
from app.models.enums import UserRole

# Extracted so callers can attribute system-level events (no actor).
SYSTEM_ACTOR: uuid.UUID | None = None


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    actor_id: uuid.UUID | None = None,
    actor_role: UserRole | str | None = None,
    target_type: str | None = None,
    target_id: str | uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
    request: Request | None = None,
    salt: str = "",
) -> AuditLog:
    """Append one audit row. `salt` is the PII-minimization salt (the session
    secret); pass it explicitly so this helper stays free of settings lookups.
    """
    ip_hash: str | None = None
    user_agent_hash: str | None = None
    if request is not None and salt:
        client = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")
        if client:
            ip_hash = hash_ip(client, salt)
        if user_agent:
            user_agent_hash = hash_user_agent(user_agent, salt)

    role_value = actor_role.value if isinstance(actor_role, UserRole) else actor_role
    row = AuditLog(
        actor_id=actor_id,
        actor_role=role_value,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        payload=payload or {},
        ip_hash=ip_hash,
        user_agent_hash=user_agent_hash,
    )
    session.add(row)
    return row
