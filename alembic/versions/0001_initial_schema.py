"""Create KAVREN observation and ingestion audit tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("observation_date", sa.Date(), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("district", sa.String(length=100), nullable=False, server_default="Unknown"),
        sa.Column("market", sa.String(length=150), nullable=False),
        sa.Column("commodity", sa.String(length=120), nullable=False),
        sa.Column("variety", sa.String(length=120), nullable=False, server_default="Other"),
        sa.Column("min_price", sa.Float(), nullable=False),
        sa.Column("max_price", sa.Float(), nullable=False),
        sa.Column("modal_price", sa.Float(), nullable=False),
        sa.Column("arrival_tonnes", sa.Float(), nullable=True),
        sa.Column("source", sa.String(length=80), nullable=False, server_default="manual_csv"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("observation_date", "state", "district", "market", "commodity", "variety", name="uq_market_observation_identity"),
    )
    op.create_index("ix_market_observations_observation_date", "market_observations", ["observation_date"])
    op.create_index("ix_market_observations_state", "market_observations", ["state"])
    op.create_index("ix_market_observations_market", "market_observations", ["market"])
    op.create_index("ix_market_observations_commodity", "market_observations", ["commodity"])
    op.create_index("ix_observation_state_commodity_date", "market_observations", ["state", "commodity", "observation_date"])
    op.create_index("ix_observation_market_commodity_date", "market_observations", ["market", "commodity", "observation_date"])
    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("rows_seen", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("ingestion_runs")
    op.drop_index("ix_observation_market_commodity_date", table_name="market_observations")
    op.drop_index("ix_observation_state_commodity_date", table_name="market_observations")
    op.drop_index("ix_market_observations_commodity", table_name="market_observations")
    op.drop_index("ix_market_observations_market", table_name="market_observations")
    op.drop_index("ix_market_observations_state", table_name="market_observations")
    op.drop_index("ix_market_observations_observation_date", table_name="market_observations")
    op.drop_table("market_observations")
