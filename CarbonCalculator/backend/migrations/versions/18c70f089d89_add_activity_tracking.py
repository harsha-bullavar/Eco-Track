"""add_activity_tracking

Revision ID: 18c70f089d89
Revises: 
Create Date: 2026-12-08 21:19:56.287895

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '18c70f089d89'
down_revision = None
branch_labels = None
depends_on = None


def _create_activity_table():
    op.create_table(
        "activity_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("activity_type", sa.String(length=80), nullable=False),
        sa.Column("input_quantity", sa.Numeric(precision=50, scale=28), nullable=False),
        sa.Column("input_unit", sa.String(length=32), nullable=False),
        sa.Column("activity_date", sa.Date(), nullable=False),
        sa.Column("emissions_kg_co2e", sa.Numeric(precision=50, scale=28), nullable=False),
        sa.Column("gas_coverage", sa.Text(), nullable=False),
        sa.Column("calculation_boundary", sa.Text(), nullable=False),
        sa.Column("emissions_basis", sa.String(length=32), nullable=False),
        sa.Column("emission_factor_id", sa.String(length=120), nullable=True),
        sa.Column("factor_value", sa.Numeric(precision=50, scale=28), nullable=True),
        sa.Column("factor_unit", sa.String(length=64), nullable=True),
        sa.Column("factor_version", sa.String(length=80), nullable=True),
        sa.Column("source_provenance", sa.Text(), nullable=False),
        sa.Column("calculation_provenance", sa.Text(), nullable=False),
        sa.Column("is_international_proxy", sa.Boolean(), nullable=False),
        sa.Column("geographic_applicability", sa.String(length=2), nullable=True),
        sa.Column("target_country", sa.String(length=2), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "input_quantity >= 0",
            name="ck_activity_quantity_nonnegative",
        ),
        sa.CheckConstraint(
            "emissions_kg_co2e >= 0",
            name="ck_activity_emissions_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_activity_user_idempotency",
        ),
    )
def _create_estimate_table():
    op.create_table(
        "footprint_estimate",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("target_country", sa.String(length=2), nullable=False),
        sa.Column("basis", sa.String(length=32), nullable=False),
        sa.Column("total_kg_co2e", sa.Numeric(precision=50, scale=28), nullable=False),
        sa.Column("category_totals", sa.Text(), nullable=False),
        sa.Column("calculation_provenance", sa.Text(), nullable=False),
        sa.Column("proxy_used", sa.Boolean(), nullable=False),
        sa.Column("coverage_notice", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "total_kg_co2e >= 0",
            name="ck_estimate_emissions_nonnegative",
        ),
        sa.CheckConstraint(
            "basis = 'annualized_estimate'",
            name="ck_estimate_annualized_basis",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("activity_record"):
        _create_activity_table()
    if not inspector.has_table("footprint_estimate"):
        _create_estimate_table()

    indexes_by_table = {
        "activity_record": (
            ("ix_activity_user_date", ["user_id", "activity_date"]),
            (
                "ix_activity_user_category_date",
                ["user_id", "category", "activity_date"],
            ),
        ),
        "footprint_estimate": (
            ("ix_estimate_user_created", ["user_id", "created_at"]),
        ),
    }
    inspector = sa.inspect(bind)
    for table, indexes in indexes_by_table.items():
        existing_indexes = {
            index["name"] for index in inspector.get_indexes(table)
        }
        for index_name, columns in indexes:
            if index_name not in existing_indexes:
                op.create_index(index_name, table, columns)


def downgrade():
    raise RuntimeError(
        "This additive migration is intentionally irreversible to protect stored activity and estimate records."
    )
