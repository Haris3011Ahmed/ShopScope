"""add sale_items.unit_cost

Revision ID: a1c3e5f7b9d2
Revises: 8750843428d5
Create Date: 2026-11-27 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c3e5f7b9d2'
down_revision: Union[str, None] = '8750843428d5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'sale_items',
        sa.Column('unit_cost', sa.Float(), server_default=sa.text('0'), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('sale_items', 'unit_cost')
