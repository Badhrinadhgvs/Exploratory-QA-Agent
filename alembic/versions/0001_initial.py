"""initial control plane schema

Revision ID: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("projects", sa.Column("id", sa.String(36), primary_key=True), sa.Column("name", sa.String(200), nullable=False, unique=True), sa.Column("owner_id", sa.String(200), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_table("targets", sa.Column("id", sa.String(36), primary_key=True), sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id"), nullable=False), sa.Column("name", sa.String(200), nullable=False), sa.Column("base_url", sa.String(2048), nullable=False), sa.Column("policy", sa.JSON(), nullable=False), sa.Column("status", sa.String(30), nullable=False))
    op.create_index("ix_targets_project_id", "targets", ["project_id"])
    op.create_table("runs", sa.Column("id", sa.String(36), primary_key=True), sa.Column("target_id", sa.String(36), sa.ForeignKey("targets.id"), nullable=False), sa.Column("status", sa.String(30), nullable=False), sa.Column("policy_snapshot", sa.JSON(), nullable=False), sa.Column("budget", sa.JSON(), nullable=False), sa.Column("cancel_requested_at", sa.DateTime(timezone=True)), sa.Column("terminal_reason", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_runs_target_id", "runs", ["target_id"])
    op.create_index("ix_runs_status", "runs", ["status"])
    op.create_table("jobs", sa.Column("id", sa.String(36), primary_key=True), sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False), sa.Column("kind", sa.String(60), nullable=False), sa.Column("status", sa.String(30), nullable=False), sa.Column("payload", sa.JSON(), nullable=False), sa.Column("available_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("lease_owner", sa.String(200)), sa.Column("lease_expires_at", sa.DateTime(timezone=True)), sa.Column("attempt", sa.Integer(), nullable=False), sa.Column("max_attempts", sa.Integer(), nullable=False), sa.Column("last_error", sa.Text()))
    op.create_index("ix_jobs_run_id", "jobs", ["run_id"])
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_available_at", "jobs", ["available_at"])
    op.create_table("findings", sa.Column("id", sa.String(36), primary_key=True), sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False), sa.Column("signature", sa.String(500), nullable=False), sa.Column("status", sa.String(30), nullable=False), sa.Column("predicate", sa.String(120), nullable=False), sa.Column("summary", sa.Text(), nullable=False), sa.Column("evidence", sa.JSON(), nullable=False), sa.Column("version", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.UniqueConstraint("run_id", "signature", name="uq_finding_run_signature"))
    op.create_index("ix_findings_run_id", "findings", ["run_id"])
    op.create_table("review_decisions", sa.Column("id", sa.String(36), primary_key=True), sa.Column("finding_id", sa.String(36), sa.ForeignKey("findings.id"), nullable=False), sa.Column("reviewer", sa.String(200), nullable=False), sa.Column("decision", sa.String(30), nullable=False), sa.Column("rationale", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_review_decisions_finding_id", "review_decisions", ["finding_id"])


def downgrade() -> None:
    op.drop_table("review_decisions")
    op.drop_table("findings")
    op.drop_table("jobs")
    op.drop_table("runs")
    op.drop_table("targets")
    op.drop_table("projects")
