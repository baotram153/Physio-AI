"""procrastinate job queue schema

Creates the Postgres objects the Procrastinate queue needs (tables, enums,
composite types, functions, triggers) — plan §2, §3, §4: the queue is
Postgres-backed (deliberately no Redis) and lives in the same database as the
domain data.

The DDL comes from the pinned procrastinate version (uv.lock) via its
SchemaManager, executed one statement at a time because the asyncpg driver
cannot prepare multi-statement scripts. The migration chain — not a runtime
command — owns the queue schema, so fresh environments get it from
`make db-upgrade` like every other table.

Revision ID: d9c4b170e8a2
Revises: b41a6ef08c2d
Create Date: 2026-11-14 10:58:00.000000
"""

from collections.abc import Sequence
from importlib.metadata import version as _package_version

from alembic import op
from procrastinate import schema as procrastinate_schema

from app.db.sql_split import split_sql_statements

revision: str = "d9c4b170e8a2"
down_revision: str | None = "b41a6ef08c2d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The upgrade applies whatever schema the *installed* procrastinate ships;
# the downgrade below is the hand-written complement of this exact version.
# The pin forces a deliberate reconciliation whenever uv.lock bumps the
# package: review the schema diff, update the downgrade SQL, and move the pin.
_PINNED_PROCRASTINATE_VERSION = "3.11.0"


def _check_pinned_version() -> None:
    installed = _package_version("procrastinate")
    if installed != _PINNED_PROCRASTINATE_VERSION:
        raise RuntimeError(
            f"procrastinate {installed} is installed, but this migration was "
            f"written against {_PINNED_PROCRASTINATE_VERSION}. Review the "
            "procrastinate schema diff, update the upgrade/downgrade SQL and "
            "the pin together (uv.lock changes must be deliberate)."
        )

_DOWNGRADE_SQL = """
DROP TABLE IF EXISTS procrastinate_events CASCADE;
DROP TABLE IF EXISTS procrastinate_periodic_defers CASCADE;
DROP TABLE IF EXISTS procrastinate_jobs CASCADE;
DROP TABLE IF EXISTS procrastinate_workers CASCADE;
DROP FUNCTION IF EXISTS procrastinate_defer_jobs_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_defer_periodic_job_v2 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_fetch_job_v2 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_finish_job_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_cancel_job_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_retry_job_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_retry_job_v2 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_notify_queue_job_inserted_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_notify_queue_abort_job_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_trigger_function_status_events_insert_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_trigger_function_status_events_update_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_trigger_function_scheduled_events_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_trigger_abort_requested_events_procedure_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_unlink_periodic_defers_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_register_worker_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_unregister_worker_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_update_heartbeat_v1 CASCADE;
DROP FUNCTION IF EXISTS procrastinate_prune_stalled_workers_v1 CASCADE;
DROP TYPE IF EXISTS procrastinate_job_status CASCADE;
DROP TYPE IF EXISTS procrastinate_job_event_type CASCADE;
DROP TYPE IF EXISTS procrastinate_job_to_defer_v1 CASCADE;
"""


def upgrade() -> None:
    _check_pinned_version()
    for statement in split_sql_statements(procrastinate_schema.SchemaManager.get_schema()):
        op.execute(statement)


def downgrade() -> None:
    _check_pinned_version()
    for statement in split_sql_statements(_DOWNGRADE_SQL):
        op.execute(statement)
