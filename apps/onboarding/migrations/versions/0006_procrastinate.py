"""Job queue schema for procrastinate 3.12.0 (P1-8).

The SQL comes from the pinned procrastinate package. When procrastinate is upgraded, add a
migration that applies its versioned migration scripts; do not edit this one.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-13
"""

from __future__ import annotations

from alembic import op
from procrastinate.schema import SchemaManager

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(SchemaManager.get_schema())


def downgrade() -> None:
    for table in (
        "procrastinate_events",
        "procrastinate_periodic_defers",
        "procrastinate_workers",
        "procrastinate_jobs",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute(
        """
        DO $$
        DECLARE fn regprocedure;
        BEGIN
            FOR fn IN
                SELECT p.oid::regprocedure FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE p.proname LIKE 'procrastinate%' AND n.nspname = current_schema()
            LOOP
                EXECUTE 'DROP FUNCTION IF EXISTS ' || fn || ' CASCADE';
            END LOOP;
        END $$;
        """
    )
    op.execute(
        "DROP TYPE IF EXISTS procrastinate_job_event_type, procrastinate_job_status, "
        "procrastinate_job_to_defer_v2, procrastinate_lock_mode CASCADE"
    )
