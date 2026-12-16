"""stores: businesses table, business_id on every table, row-level security

Revision ID: d4e6f8a0b2c3
Revises: c7d2e4f6a8b1
Create Date: 2026-12-16 18:00:00.000000

Existing data becomes the first store. Its store code is printed here, and
`flask --app api.index list-stores` shows it again later. Owners then sign in
with store code + username + password.
"""
import os
import secrets
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4e6f8a0b2c3'
down_revision: Union[str, None] = 'c7d2e4f6a8b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Kept here (not imported from the app) so this migration never changes after it ships.
TENANT_TABLES = (
    "users", "categories", "products", "sales", "sale_items", "purchases",
    "returns", "return_items", "expenses", "product_metrics",
)
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CONDITION = ("current_setting('app.rls_bypass', true) = 'on' OR "
             "business_id = NULLIF(current_setting('app.business_id', true), '')::integer")


def _is_postgres():
    return op.get_bind().dialect.name == "postgresql"


def _unique_name(table, columns):
    for constraint in sa.inspect(op.get_bind()).get_unique_constraints(table):
        if constraint["column_names"] == columns:
            return constraint["name"]
    return None


def _has_rows(conn):
    return any(conn.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first() for table in TENANT_TABLES)


def upgrade() -> None:
    op.create_table(
        "businesses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("business_type", sa.String(length=40), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"
                  if _is_postgres() else "CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )

    conn = op.get_bind()
    store_id = None
    if _has_rows(conn):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        conn.execute(sa.text(
            "INSERT INTO businesses (code, name, business_type, country, currency, timezone) "
            "VALUES (:code, :name, 'General Store', 'PK', 'PKR', :tz)"),
            {"code": code, "name": "My Store", "tz": os.getenv("BUSINESS_TIMEZONE") or "Asia/Karachi"})
        store_id = conn.execute(sa.text("SELECT id FROM businesses WHERE code = :code"), {"code": code}).scalar_one()
        print(f"\n  Existing data moved into the first store. STORE CODE: {code}\n"
              f"  Sign in with this code. Rename the store and set its currency under Store settings.\n")

    for table in TENANT_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("business_id", sa.Integer(), nullable=True))
        if store_id is not None:
            conn.execute(sa.text(f"UPDATE {table} SET business_id = :id"), {"id": store_id})
        with op.batch_alter_table(table) as batch:
            batch.alter_column("business_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(f"fk_{table}_business_id", "businesses", ["business_id"], ["id"])
            batch.create_index(f"ix_{table}_business_id", ["business_id"])

    # Usernames and category names become unique per store instead of across the whole app.
    for table, column, new_name in (("users", "username", "uq_users_business_username"),
                                    ("categories", "name", "uq_categories_business_name")):
        old_name = _unique_name(table, [column])
        with op.batch_alter_table(table) as batch:
            if old_name:
                batch.drop_constraint(old_name, type_="unique")
            batch.create_unique_constraint(new_name, ["business_id", column])

    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("must_change_password", sa.Boolean(), nullable=False,
                                   server_default=sa.text("false")))

    if _is_postgres():
        for table in TENANT_TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(f"CREATE POLICY store_isolation ON {table} USING ({CONDITION}) WITH CHECK ({CONDITION})")


def downgrade() -> None:
    conn = op.get_bind()
    if conn.execute(sa.text("SELECT count(*) FROM businesses")).scalar_one() > 1:
        raise RuntimeError("More than one store exists; downgrading would merge their data. Refusing.")
    if _is_postgres():
        for table in TENANT_TABLES:
            op.execute(f"DROP POLICY IF EXISTS store_isolation ON {table}")
            op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("must_change_password")
    for table, column, new_name, old_name in (
            ("users", "username", "uq_users_business_username", "users_username_key"),
            ("categories", "name", "uq_categories_business_name", "categories_name_key")):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(new_name, type_="unique")
            batch.create_unique_constraint(old_name, [column])
    for table in TENANT_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_business_id")
            batch.drop_constraint(f"fk_{table}_business_id", type_="foreignkey")
            batch.drop_column("business_id")
    op.drop_table("businesses")
