"""Persist Dashboard v1 training sessions, snapshots and updates."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0001_dashboard"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dashboard_sessions",
        sa.Column("stream_id", sa.Text, primary_key=True),
        sa.Column("sequence", sa.BigInteger, nullable=False),
        sa.Column("vehicles", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("sequence >= 0", name="dashboard_sessions_sequence_nonnegative"),
    )
    op.create_table(
        "dashboard_state",
        sa.Column("singleton", sa.Boolean, primary_key=True),
        sa.Column("stream_id", sa.Text, sa.ForeignKey("dashboard_sessions.stream_id")),
        sa.CheckConstraint("singleton", name="dashboard_state_singleton"),
    )
    op.create_table(
        "dashboard_events",
        sa.Column("stream_id", sa.Text, sa.ForeignKey("dashboard_sessions.stream_id"), primary_key=True),
        sa.Column("sequence", sa.BigInteger, primary_key=True),
        sa.Column("vehicle", JSONB, nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("sequence > 0", name="dashboard_events_sequence_positive"),
    )
    op.execute("INSERT INTO dashboard_state (singleton) VALUES (true)")


def downgrade() -> None:
    op.drop_table("dashboard_events")
    op.drop_table("dashboard_state")
    op.drop_table("dashboard_sessions")
