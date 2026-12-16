"""exact NUMERIC money, foreign-key and date indexes, product_metrics

Revision ID: c7d2e4f6a8b1
Revises: a1c3e5f7b9d2
Create Date: 2026-12-16 09:00:00.000000

Money columns were double-precision floats. They become NUMERIC: prices and
totals keep 2 decimals, unit and average costs keep 4. Existing values are
rounded once, in the database, during the type change.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7d2e4f6a8b1'
down_revision: Union[str, None] = 'a1c3e5f7b9d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, column, scale)
MONEY_COLUMNS = [
    ("products", "cost_price", 4),
    ("products", "sell_price", 2),
    ("sales", "total_amount", 2),
    ("sale_items", "unit_price", 2),
    ("sale_items", "unit_cost", 4),
    ("sale_items", "subtotal", 2),
    ("purchases", "unit_cost", 4),
    ("expenses", "amount", 2),
]

# (table, column): the index name follows SQLAlchemy's ix_<table>_<column> convention.
INDEXES = [
    ("products", "category_id"),
    ("sales", "cashier_id"),
    ("sales", "created_at"),
    ("sale_items", "sale_id"),
    ("sale_items", "product_id"),
    ("purchases", "product_id"),
    ("purchases", "created_at"),
    ("returns", "sale_id"),
    ("return_items", "return_id"),
    ("return_items", "product_id"),
    ("expenses", "date"),
]


def _alter_type(table, column, new_type, using):
    if op.get_bind().dialect.name == "postgresql":
        op.alter_column(table, column, type_=new_type, existing_nullable=False, postgresql_using=using)
    else:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(column, type_=new_type, existing_nullable=False)


def upgrade() -> None:
    for table, column, scale in MONEY_COLUMNS:
        _alter_type(table, column, sa.Numeric(14, scale), f"round({column}::numeric, {scale})")

    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])

    op.create_table(
        "product_metrics",
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), primary_key=True),
        sa.Column("opening_qty", sa.Integer(), nullable=False),
        sa.Column("avg_cost", sa.Numeric(14, 4), nullable=False),
        sa.Column("fifo_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("fifo_unit_cost", sa.Numeric(14, 4), nullable=False),
        sa.Column("fifo_cogs", sa.Numeric(14, 2), nullable=False),
        sa.Column("avg_age_days", sa.Numeric(8, 1), nullable=False),
        sa.Column("oldest_age_days", sa.Integer(), nullable=False),
        sa.Column("qty_0_30", sa.Integer(), nullable=False),
        sa.Column("qty_31_60", sa.Integer(), nullable=False),
        sa.Column("qty_61_90", sa.Integer(), nullable=False),
        sa.Column("qty_90_plus", sa.Integer(), nullable=False),
        sa.Column("flag", sa.String(length=30), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("product_metrics")
    for table, column in INDEXES:
        op.drop_index(f"ix_{table}_{column}", table_name=table)
    for table, column, _ in MONEY_COLUMNS:
        _alter_type(table, column, sa.Float(), f"{column}::double precision")
