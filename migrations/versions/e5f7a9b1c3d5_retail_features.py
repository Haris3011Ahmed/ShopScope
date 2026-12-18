"""retail features: suppliers, customers, purchase orders, stock adjustments,
till shifts, product photos, barcodes/SKUs, discounts and tax

Revision ID: e5f7a9b1c3d5
Revises: d4e6f8a0b2c3
Create Date: 2026-12-18 07:10:21.356886

Existing sales keep their numbers: subtotal is filled from the total, and each
past return's refund is worked out from what was paid for the returned items.
New store-owned tables get the same row-level security as the others.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e5f7a9b1c3d5'
down_revision: Union[str, None] = 'd4e6f8a0b2c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_TABLES = ("customers", "suppliers", "purchase_orders", "purchase_order_items", "shifts",
              "cash_movements", "product_images", "stock_adjustments")
CONDITION = ("current_setting('app.rls_bypass', true) = 'on' OR "
             "business_id = NULLIF(current_setting('app.business_id', true), '')::integer")
# (table, column, referenced table) for the new foreign keys on existing tables.
NEW_FOREIGN_KEYS = (
    ("products", "supplier_id", "suppliers"),
    ("purchases", "order_id", "purchase_orders"),
    ("purchases", "supplier_id", "suppliers"),
    ("returns", "shift_id", "shifts"),
    ("sales", "customer_id", "customers"),
    ("sales", "shift_id", "shifts"),
)


def _is_postgres():
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    op.create_table('customers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('phone', sa.String(length=30), nullable=True),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_customers_business_id'), 'customers', ['business_id'], unique=False)
    op.create_index(op.f('ix_customers_phone'), 'customers', ['phone'], unique=False)
    op.create_table('suppliers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('contact_name', sa.String(length=100), nullable=True),
    sa.Column('phone', sa.String(length=30), nullable=True),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('business_id', 'name', name='uq_suppliers_business_name')
    )
    op.create_index(op.f('ix_suppliers_business_id'), 'suppliers', ['business_id'], unique=False)
    op.create_table('purchase_orders',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('supplier_id', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(length=20), server_default=sa.text("'draft'"), nullable=False),
    sa.Column('expected_date', sa.Date(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('created_by', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ordered_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'ordered', 'partial', 'received', 'cancelled')", name='ck_purchase_orders_status'),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['supplier_id'], ['suppliers.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_purchase_orders_business_id'), 'purchase_orders', ['business_id'], unique=False)
    op.create_index(op.f('ix_purchase_orders_supplier_id'), 'purchase_orders', ['supplier_id'], unique=False)
    op.create_table('shifts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('opened_by', sa.Integer(), nullable=False),
    sa.Column('opened_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('opening_float', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.Column('closed_by', sa.Integer(), nullable=True),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('counted_cash', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=True),
    sa.Column('expected_cash', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.CheckConstraint('opening_float >= 0', name='ck_shifts_float_nonneg'),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['closed_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['opened_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shifts_business_id'), 'shifts', ['business_id'], unique=False)
    op.create_index(op.f('ix_shifts_opened_by'), 'shifts', ['opened_by'], unique=False)
    op.create_table('cash_movements',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('shift_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=3), nullable=False),
    sa.Column('amount', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.Column('reason', sa.String(length=200), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.CheckConstraint("kind IN ('in', 'out')", name='ck_cash_movements_kind'),
    sa.CheckConstraint('amount > 0', name='ck_cash_movements_amount_positive'),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cash_movements_business_id'), 'cash_movements', ['business_id'], unique=False)
    op.create_index(op.f('ix_cash_movements_shift_id'), 'cash_movements', ['shift_id'], unique=False)
    op.create_table('product_images',
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('content_type', sa.String(length=40), nullable=False),
    sa.Column('data', sa.LargeBinary(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ),
    sa.PrimaryKeyConstraint('product_id')
    )
    op.create_index(op.f('ix_product_images_business_id'), 'product_images', ['business_id'], unique=False)
    op.create_table('purchase_order_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('order_id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('quantity_ordered', sa.Integer(), nullable=False),
    sa.Column('quantity_received', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('unit_cost', sa.Numeric(precision=14, scale=4, asdecimal=False), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.CheckConstraint('quantity_ordered > 0', name='ck_po_items_qty_positive'),
    sa.CheckConstraint('quantity_received >= 0', name='ck_po_items_received_nonneg'),
    sa.CheckConstraint('unit_cost >= 0', name='ck_po_items_cost_nonneg'),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['order_id'], ['purchase_orders.id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_purchase_order_items_business_id'), 'purchase_order_items', ['business_id'], unique=False)
    op.create_index(op.f('ix_purchase_order_items_order_id'), 'purchase_order_items', ['order_id'], unique=False)
    op.create_index(op.f('ix_purchase_order_items_product_id'), 'purchase_order_items', ['product_id'], unique=False)
    op.create_table('stock_adjustments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('stock_after', sa.Integer(), nullable=False),
    sa.Column('reason', sa.String(length=20), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('unit_cost', sa.Numeric(precision=14, scale=4, asdecimal=False), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('business_id', sa.Integer(), nullable=False),
    sa.CheckConstraint('quantity <> 0', name='ck_stock_adjustments_qty_nonzero'),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_stock_adjustments_business_id'), 'stock_adjustments', ['business_id'], unique=False)
    op.create_index(op.f('ix_stock_adjustments_created_at'), 'stock_adjustments', ['created_at'], unique=False)
    op.create_index(op.f('ix_stock_adjustments_product_id'), 'stock_adjustments', ['product_id'], unique=False)
    op.add_column('businesses', sa.Column('address', sa.String(length=200), nullable=True))
    op.add_column('businesses', sa.Column('receipt_footer', sa.String(length=300), nullable=True))
    op.add_column('businesses', sa.Column('prices_include_tax', sa.Boolean(), server_default=sa.text('true'), nullable=False))
    op.add_column('businesses', sa.Column('default_tax_rate', sa.Numeric(precision=5, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('businesses', sa.Column('lead_time_days', sa.Integer(), server_default=sa.text('7'), nullable=False))
    op.add_column('products', sa.Column('sku', sa.String(length=64), nullable=True))
    op.add_column('products', sa.Column('barcode', sa.String(length=64), nullable=True))
    op.add_column('products', sa.Column('unit', sa.String(length=16), server_default=sa.text("'pcs'"), nullable=False))
    op.add_column('products', sa.Column('tax_rate', sa.Numeric(precision=5, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('products', sa.Column('supplier_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_products_supplier_id'), 'products', ['supplier_id'], unique=False)
    op.create_unique_constraint('uq_products_business_barcode', 'products', ['business_id', 'barcode'])
    op.create_unique_constraint('uq_products_business_sku', 'products', ['business_id', 'sku'])
    op.create_foreign_key('fk_products_supplier_id', 'products', 'suppliers', ['supplier_id'], ['id'])
    op.add_column('purchases', sa.Column('supplier_id', sa.Integer(), nullable=True))
    op.add_column('purchases', sa.Column('order_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_purchases_order_id'), 'purchases', ['order_id'], unique=False)
    op.create_index(op.f('ix_purchases_supplier_id'), 'purchases', ['supplier_id'], unique=False)
    op.create_foreign_key('fk_purchases_order_id', 'purchases', 'purchase_orders', ['order_id'], ['id'])
    op.create_foreign_key('fk_purchases_supplier_id', 'purchases', 'suppliers', ['supplier_id'], ['id'])
    op.add_column('returns', sa.Column('refund_amount', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('returns', sa.Column('refund_method', sa.String(length=30), server_default=sa.text("'cash'"), nullable=False))
    op.add_column('returns', sa.Column('shift_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_returns_shift_id'), 'returns', ['shift_id'], unique=False)
    op.create_foreign_key('fk_returns_shift_id', 'returns', 'shifts', ['shift_id'], ['id'])
    op.add_column('sale_items', sa.Column('discount_amount', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('sale_items', sa.Column('tax_amount', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('sales', sa.Column('customer_id', sa.Integer(), nullable=True))
    op.add_column('sales', sa.Column('shift_id', sa.Integer(), nullable=True))
    op.add_column('sales', sa.Column('subtotal', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('sales', sa.Column('discount_amount', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('sales', sa.Column('tax_amount', sa.Numeric(precision=14, scale=2, asdecimal=False), server_default=sa.text('0'), nullable=False))
    op.add_column('sales', sa.Column('amount_tendered', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=True))
    op.add_column('sales', sa.Column('change_due', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=True))
    op.add_column('sales', sa.Column('note', sa.String(length=300), nullable=True))
    op.create_index(op.f('ix_sales_customer_id'), 'sales', ['customer_id'], unique=False)
    op.create_index(op.f('ix_sales_shift_id'), 'sales', ['shift_id'], unique=False)
    op.create_foreign_key('fk_sales_customer_id', 'sales', 'customers', ['customer_id'], ['id'])
    op.create_foreign_key('fk_sales_shift_id', 'sales', 'shifts', ['shift_id'], ['id'])

    # Existing sales had no discounts or tax: the subtotal is the total.
    op.execute("UPDATE sales SET subtotal = total_amount")
    # image_path used to hold a file path on the server's disk, which Vercel does not keep.
    # It now holds the version of a photo stored in product_images, so old paths are cleared.
    op.execute("UPDATE products SET image_path = NULL")
    # Past refunds: what the customer paid per unit of each returned line.
    op.execute("""
        UPDATE returns SET refund_amount = COALESCE((
            SELECT SUM(ri.quantity * si.subtotal / si.quantity)
            FROM return_items ri
            JOIN sale_items si ON si.sale_id = returns.sale_id AND si.product_id = ri.product_id
            WHERE ri.return_id = returns.id), 0)
    """)
    if _is_postgres():
        for table in NEW_TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(f"CREATE POLICY store_isolation ON {table} USING ({CONDITION}) WITH CHECK ({CONDITION})")


def downgrade() -> None:
    if _is_postgres():
        for table in NEW_TABLES:
            op.execute(f"DROP POLICY IF EXISTS store_isolation ON {table}")
    op.drop_constraint('fk_sales_shift_id', 'sales', type_='foreignkey')
    op.drop_constraint('fk_sales_customer_id', 'sales', type_='foreignkey')
    op.drop_index(op.f('ix_sales_shift_id'), table_name='sales')
    op.drop_index(op.f('ix_sales_customer_id'), table_name='sales')
    op.drop_column('sales', 'note')
    op.drop_column('sales', 'change_due')
    op.drop_column('sales', 'amount_tendered')
    op.drop_column('sales', 'tax_amount')
    op.drop_column('sales', 'discount_amount')
    op.drop_column('sales', 'subtotal')
    op.drop_column('sales', 'shift_id')
    op.drop_column('sales', 'customer_id')
    op.drop_column('sale_items', 'tax_amount')
    op.drop_column('sale_items', 'discount_amount')
    op.drop_constraint('fk_returns_shift_id', 'returns', type_='foreignkey')
    op.drop_index(op.f('ix_returns_shift_id'), table_name='returns')
    op.drop_column('returns', 'shift_id')
    op.drop_column('returns', 'refund_method')
    op.drop_column('returns', 'refund_amount')
    op.drop_constraint('fk_purchases_supplier_id', 'purchases', type_='foreignkey')
    op.drop_constraint('fk_purchases_order_id', 'purchases', type_='foreignkey')
    op.drop_index(op.f('ix_purchases_supplier_id'), table_name='purchases')
    op.drop_index(op.f('ix_purchases_order_id'), table_name='purchases')
    op.drop_column('purchases', 'order_id')
    op.drop_column('purchases', 'supplier_id')
    op.drop_constraint('fk_products_supplier_id', 'products', type_='foreignkey')
    op.drop_constraint('uq_products_business_sku', 'products', type_='unique')
    op.drop_constraint('uq_products_business_barcode', 'products', type_='unique')
    op.drop_index(op.f('ix_products_supplier_id'), table_name='products')
    op.drop_column('products', 'supplier_id')
    op.drop_column('products', 'tax_rate')
    op.drop_column('products', 'unit')
    op.drop_column('products', 'barcode')
    op.drop_column('products', 'sku')
    op.drop_column('businesses', 'lead_time_days')
    op.drop_column('businesses', 'default_tax_rate')
    op.drop_column('businesses', 'prices_include_tax')
    op.drop_column('businesses', 'receipt_footer')
    op.drop_column('businesses', 'address')
    op.drop_index(op.f('ix_stock_adjustments_product_id'), table_name='stock_adjustments')
    op.drop_index(op.f('ix_stock_adjustments_created_at'), table_name='stock_adjustments')
    op.drop_index(op.f('ix_stock_adjustments_business_id'), table_name='stock_adjustments')
    op.drop_table('stock_adjustments')
    op.drop_index(op.f('ix_purchase_order_items_product_id'), table_name='purchase_order_items')
    op.drop_index(op.f('ix_purchase_order_items_order_id'), table_name='purchase_order_items')
    op.drop_index(op.f('ix_purchase_order_items_business_id'), table_name='purchase_order_items')
    op.drop_table('purchase_order_items')
    op.drop_index(op.f('ix_product_images_business_id'), table_name='product_images')
    op.drop_table('product_images')
    op.drop_index(op.f('ix_cash_movements_shift_id'), table_name='cash_movements')
    op.drop_index(op.f('ix_cash_movements_business_id'), table_name='cash_movements')
    op.drop_table('cash_movements')
    op.drop_index(op.f('ix_shifts_opened_by'), table_name='shifts')
    op.drop_index(op.f('ix_shifts_business_id'), table_name='shifts')
    op.drop_table('shifts')
    op.drop_index(op.f('ix_purchase_orders_supplier_id'), table_name='purchase_orders')
    op.drop_index(op.f('ix_purchase_orders_business_id'), table_name='purchase_orders')
    op.drop_table('purchase_orders')
    op.drop_index(op.f('ix_suppliers_business_id'), table_name='suppliers')
    op.drop_table('suppliers')
    op.drop_index(op.f('ix_customers_phone'), table_name='customers')
    op.drop_index(op.f('ix_customers_business_id'), table_name='customers')
    op.drop_table('customers')
