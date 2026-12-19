"""Схема PostgreSQL для учебных снимков и событий Dashboard v1."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


metadata = sa.MetaData()

sessions = sa.Table(
    "dashboard_sessions", metadata,
    sa.Column("stream_id", sa.Text, primary_key=True),
    sa.Column("sequence", sa.BigInteger, nullable=False),
    sa.Column("vehicles", JSONB, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.CheckConstraint("sequence >= 0", name="dashboard_sessions_sequence_nonnegative"),
)

state = sa.Table(
    "dashboard_state", metadata,
    sa.Column("singleton", sa.Boolean, primary_key=True),
    sa.Column("stream_id", sa.Text, sa.ForeignKey("dashboard_sessions.stream_id")),
    sa.CheckConstraint("singleton", name="dashboard_state_singleton"),
)

events = sa.Table(
    "dashboard_events", metadata,
    sa.Column("stream_id", sa.Text, sa.ForeignKey("dashboard_sessions.stream_id"), primary_key=True),
    sa.Column("sequence", sa.BigInteger, primary_key=True),
    sa.Column("vehicle", JSONB, nullable=False),
    sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.CheckConstraint("sequence > 0", name="dashboard_events_sequence_positive"),
)
