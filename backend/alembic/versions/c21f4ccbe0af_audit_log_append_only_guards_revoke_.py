"""audit log append-only guards (revoke + trigger)

Two defense layers on top of the service-layer INSERT-only convention
(plan §3 / §7):

1. REVOKE UPDATE, DELETE FROM PUBLIC — the app role (in production the API
   connects with a dedicated non-owner role) and any member of PUBLIC cannot
   rewrite audit history even if the application layer is compromised.
2. A BEFORE UPDATE OR DELETE trigger guard — fires for every role including
   the table owner, so even a direct superuser UPDATE/DELETE from the app
   connection raises instead of mutating history.

Downgrade restores default privileges (tables grant nothing to PUBLIC by
default) and drops the guard, for migration rollbacks only.

Revision ID: c21f4ccbe0af
Revises: f187b93704a7
Create Date: 2026-11-13 15:36:24.068445
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c21f4ccbe0af"
down_revision: str | None = "f187b93704a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("REVOKE UPDATE, DELETE ON audit_log FROM PUBLIC")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION physio_audit_log_append_only() RETURNS trigger
        AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log is append-only: % on row % is forbidden', TG_OP, OLD.id;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_log_append_only_guard
            BEFORE UPDATE OR DELETE ON audit_log
            FOR EACH ROW EXECUTE FUNCTION physio_audit_log_append_only()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_log_append_only_guard ON audit_log")
    op.execute("DROP FUNCTION IF EXISTS physio_audit_log_append_only()")
    op.execute("GRANT UPDATE, DELETE ON audit_log TO PUBLIC")
