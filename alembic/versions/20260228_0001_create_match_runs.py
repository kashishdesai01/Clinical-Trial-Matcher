"""create match_runs table

Revision ID: 20260228_0001
Revises:
Create Date: 2026-02-28 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260228_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "match_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_id_hash", sa.String(length=128), nullable=False),
        sa.Column("input_source", sa.String(length=32), nullable=False),
        sa.Column("total_candidates_evaluated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status_eligible", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status_ineligible", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status_needs_review", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("options_json", sa.JSON(), nullable=False),
        sa.Column("warnings_json", sa.JSON(), nullable=False),
        sa.Column("matches_json", sa.JSON(), nullable=False),
        sa.Column("fhir_extraction_summary_json", sa.JSON(), nullable=True),
        sa.Column("audit_record_hash", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_match_runs_processed_at", "match_runs", ["processed_at"], unique=False)
    op.create_index("ix_match_runs_patient_id_hash", "match_runs", ["patient_id_hash"], unique=False)
    op.create_index("ix_match_runs_run_id", "match_runs", ["run_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_match_runs_run_id", table_name="match_runs")
    op.drop_index("ix_match_runs_patient_id_hash", table_name="match_runs")
    op.drop_index("ix_match_runs_processed_at", table_name="match_runs")
    op.drop_table("match_runs")

