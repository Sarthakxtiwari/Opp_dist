"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# create_type=False: the types are created explicitly below (once each), then
# reused across multiple table columns (e.g. predicted_class on both
# opportunities and distribution_transactions) — letting op.create_table
# auto-create them too would try CREATE TYPE a second time and fail.
# Must use postgresql.ENUM (not the generic sa.Enum) — create_type is silently
# dropped when a generic sa.Enum gets adapted to the native PG type otherwise.
predicted_class = postgresql.ENUM(
    "WON", "LOST", name="predicted_class_enum", create_type=False
)
opportunity_status = postgresql.ENUM(
    "POOLED", "DISTRIBUTED", name="opportunity_status_enum", create_type=False
)
transaction_reason = postgresql.ENUM(
    "INITIAL_ASSIGNMENT",
    "COMMISSION_REVISED",
    "CLASS_FLIPPED",
    "NODE_DELETED_REASSIGNMENT",
    name="transaction_reason_enum",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    predicted_class.create(bind, checkfirst=True)
    opportunity_status.create(bind, checkfirst=True)
    transaction_reason.create(bind, checkfirst=True)

    op.create_table(
        "territories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_territories_name", "territories", ["name"])

    op.create_table(
        "nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("territory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("territories.id"), nullable=False),
        sa.Column("gained_commission_won", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("gained_commission_lost", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("seed_commission_won", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("seed_commission_lost", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_nodes_territory_id", "nodes", ["territory_id"])

    op.create_table(
        "opportunities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("external_id", sa.String(), nullable=False, unique=True),
        sa.Column("territory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("territories.id"), nullable=False),
        sa.Column("predicted_class", predicted_class, nullable=False),
        sa.Column("revenue", sa.Numeric(18, 2), nullable=True),
        sa.Column("commission_rate", sa.Numeric(9, 6), nullable=True),
        sa.Column("commission", sa.Numeric(18, 2), nullable=True),
        sa.Column("status", opportunity_status, nullable=False),
        sa.Column("assigned_node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("nodes.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_opportunities_external_id", "opportunities", ["external_id"])
    op.create_index("ix_opportunities_territory_id", "opportunities", ["territory_id"])
    op.create_index("ix_opportunities_assigned_node_id", "opportunities", ["assigned_node_id"])

    op.create_table(
        "distribution_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunities.id"), nullable=False),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("nodes.id"), nullable=False),
        sa.Column("territory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("territories.id"), nullable=False),
        sa.Column("track", predicted_class, nullable=False),
        sa.Column("commission_delta", sa.Numeric(18, 2), nullable=False),
        sa.Column("reason", transaction_reason, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_dt_opportunity_id", "distribution_transactions", ["opportunity_id"])
    op.create_index("ix_dt_node_id", "distribution_transactions", ["node_id"])
    op.create_index("ix_dt_territory_id", "distribution_transactions", ["territory_id"])


def downgrade() -> None:
    op.drop_table("distribution_transactions")
    op.drop_table("opportunities")
    op.drop_table("nodes")
    op.drop_table("territories")
    bind = op.get_bind()
    transaction_reason.drop(bind, checkfirst=True)
    opportunity_status.drop(bind, checkfirst=True)
    predicted_class.drop(bind, checkfirst=True)
