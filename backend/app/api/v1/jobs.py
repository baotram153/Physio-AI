"""Job polling endpoint (plan §4, §6.3).

`GET /api/v1/jobs/{id}` — the owning clinician session polls a JobRecord.
Job visibility is RBAC-scoped on this endpoint, not just on the page: the
route dependency re-checks the caller's clinic membership against
`JobRecord.clinic_id` and returns 403 on mismatch. Clinic-unscoped records
are visible to admins only. No audit rows here — 2s polling would flood the
append-only audit table.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import caller_clinic_ids, require_role
from app.db.session import get_session
from app.models import JobRecord, User
from app.models.enums import UserRole
from app.schemas.job import JobStatusResponse

_JOB_VIEWERS = (UserRole.ADMIN, UserRole.CLINICIAN)

router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
    dependencies=[Depends(require_role(*_JOB_VIEWERS))],
)


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job(
    job_id: uuid.UUID,
    _staff: User = Depends(require_role(*_JOB_VIEWERS)),
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    staff = _staff
    record = await session.get(JobRecord, job_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    if record.clinic_id is None:
        # Clinic-unscoped jobs (system-level) are visible to admins only.
        allowed = staff.role == UserRole.ADMIN
    else:
        allowed = record.clinic_id in await caller_clinic_ids(session, staff)
    if not allowed:
        # Cross-clinic access is a flat 403 (RBAC scope, plan §6.3).
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    return JobStatusResponse(
        id=record.id,
        type=record.type,
        status=record.status,
        mock_mode=record.mock_mode,
        error_code=record.error_code,
        retry_count=record.retry_count,
        result=record.result,
    )
