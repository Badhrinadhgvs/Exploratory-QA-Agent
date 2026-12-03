"""add immutable artifact metadata and trace events

Revision ID: 0002_artifacts_trace
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_artifacts_trace"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "artifacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("finding_id", sa.String(36), sa.ForeignKey("findings.id")),
        sa.Column("kind", sa.String(60), nullable=False),
        sa.Column("uri", sa.String(2048), nullable=False, unique=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("redaction_status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_artifacts_run_id", "artifacts", ["run_id"])
    op.create_index("ix_artifacts_finding_id", "artifacts", ["finding_id"])
    op.create_table(
        "trace_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("correlation_id", sa.String(100), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("run_id", "sequence", name="uq_trace_run_sequence"),
    )
    op.create_index("ix_trace_events_run_id", "trace_events", ["run_id"])


def downgrade() -> None:
    op.drop_table("trace_events")
    op.drop_table("artifacts")
