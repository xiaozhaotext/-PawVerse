"""Add transactional commerce catalog, orders, payment attempts and pet entitlements."""
from alembic import op
import sqlalchemy as sa

revision='0011'
down_revision='0010'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table(
        'commerce_products',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('sku',sa.String(64),nullable=False),
        sa.Column('title',sa.String(160),nullable=False),
        sa.Column('description',sa.Text(),nullable=False,server_default=''),
        sa.Column('product_type',sa.String(24),nullable=False),
        sa.Column('price_cents',sa.Integer(),nullable=False),
        sa.Column('currency',sa.String(3),nullable=False,server_default='CNY'),
        sa.Column('stock_on_hand',sa.Integer(),nullable=True),
        sa.Column('stock_reserved',sa.Integer(),nullable=False,server_default='0'),
        sa.Column('external_url',sa.String(1000),nullable=False,server_default=''),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='SET NULL'),nullable=True),
        sa.Column('membership_days',sa.Integer(),nullable=True),
        sa.Column('status',sa.String(20),nullable=False,server_default='draft'),
        sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
        sa.UniqueConstraint('sku',name='uq_commerce_products_sku')
    )
    op.create_index('ix_commerce_products_product_type','commerce_products',['product_type'])
    op.create_index('ix_commerce_products_status','commerce_products',['status'])
    op.create_index('ix_commerce_products_event_id','commerce_products',['event_id'])
    op.create_table(
        'commerce_orders',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('order_no',sa.String(32),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('status',sa.String(24),nullable=False,server_default='pending_payment'),
        sa.Column('total_cents',sa.Integer(),nullable=False),
        sa.Column('currency',sa.String(3),nullable=False,server_default='CNY'),
        sa.Column('idempotency_key',sa.String(80),nullable=False),
        sa.Column('expires_at',sa.DateTime(),nullable=False),
        sa.UniqueConstraint('order_no',name='uq_commerce_orders_order_no'),
        sa.UniqueConstraint('user_id','idempotency_key',name='uq_commerce_order_user_idempotency')
    )
    op.create_index('ix_commerce_orders_user_id','commerce_orders',['user_id'])
    op.create_index('ix_commerce_orders_pet_id','commerce_orders',['pet_id'])
    op.create_index('ix_commerce_orders_status','commerce_orders',['status'])
    op.create_table(
        'commerce_order_items',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('order_id',sa.String(36),sa.ForeignKey('commerce_orders.id',ondelete='CASCADE'),nullable=False),
        sa.Column('product_id',sa.String(36),sa.ForeignKey('commerce_products.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('product_type',sa.String(24),nullable=False),
        sa.Column('sku_snapshot',sa.String(64),nullable=False),
        sa.Column('title_snapshot',sa.String(160),nullable=False),
        sa.Column('unit_price_cents',sa.Integer(),nullable=False),
        sa.Column('quantity',sa.Integer(),nullable=False),
        sa.Column('line_total_cents',sa.Integer(),nullable=False),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='SET NULL'),nullable=True),
        sa.Column('membership_days',sa.Integer(),nullable=True)
    )
    op.create_index('ix_commerce_order_items_order_id','commerce_order_items',['order_id'])
    op.create_index('ix_commerce_order_items_product_id','commerce_order_items',['product_id'])
    op.create_index('ix_commerce_order_items_pet_id','commerce_order_items',['pet_id'])
    op.create_table(
        'commerce_payments',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('order_id',sa.String(36),sa.ForeignKey('commerce_orders.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('provider',sa.String(40),nullable=False,server_default='unconfigured'),
        sa.Column('status',sa.String(24),nullable=False,server_default='not_configured'),
        sa.Column('amount_cents',sa.Integer(),nullable=False),
        sa.Column('currency',sa.String(3),nullable=False,server_default='CNY'),
        sa.Column('provider_payment_id',sa.String(120),nullable=True),
        sa.Column('idempotency_key',sa.String(80),nullable=False),
        sa.Column('message',sa.String(300),nullable=False,server_default=''),
        sa.UniqueConstraint('provider_payment_id',name='uq_commerce_payment_provider_id'),
        sa.UniqueConstraint('idempotency_key',name='uq_commerce_payment_idempotency')
    )
    op.create_index('ix_commerce_payments_order_id','commerce_payments',['order_id'])
    op.create_index('ix_commerce_payments_status','commerce_payments',['status'])
    op.create_table(
        'membership_entitlements',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='CASCADE'),nullable=False),
        sa.Column('order_item_id',sa.String(36),sa.ForeignKey('commerce_order_items.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('membership_key',sa.String(40),nullable=False),
        sa.Column('starts_at',sa.DateTime(),nullable=False),
        sa.Column('ends_at',sa.DateTime(),nullable=False),
        sa.Column('status',sa.String(20),nullable=False,server_default='active'),
        sa.UniqueConstraint('order_item_id',name='uq_membership_entitlement_order_item')
    )
    op.create_index('ix_membership_entitlements_user_id','membership_entitlements',['user_id'])
    op.create_index('ix_membership_entitlements_pet_id','membership_entitlements',['pet_id'])
    op.create_table(
        'commerce_cps_clicks',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('product_id',sa.String(36),sa.ForeignKey('commerce_products.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='SET NULL'),nullable=True),
        sa.Column('destination_url',sa.String(1000),nullable=False)
    )
    op.create_index('ix_commerce_cps_clicks_product_id','commerce_cps_clicks',['product_id'])
    op.create_index('ix_commerce_cps_clicks_user_id','commerce_cps_clicks',['user_id'])
    op.create_index('ix_commerce_cps_clicks_pet_id','commerce_cps_clicks',['pet_id'])

def downgrade():
    op.drop_index('ix_commerce_cps_clicks_pet_id',table_name='commerce_cps_clicks')
    op.drop_index('ix_commerce_cps_clicks_user_id',table_name='commerce_cps_clicks')
    op.drop_index('ix_commerce_cps_clicks_product_id',table_name='commerce_cps_clicks')
    op.drop_table('commerce_cps_clicks')
    op.drop_index('ix_membership_entitlements_pet_id',table_name='membership_entitlements')
    op.drop_index('ix_membership_entitlements_user_id',table_name='membership_entitlements')
    op.drop_table('membership_entitlements')
    op.drop_index('ix_commerce_payments_status',table_name='commerce_payments')
    op.drop_index('ix_commerce_payments_order_id',table_name='commerce_payments')
    op.drop_table('commerce_payments')
    op.drop_index('ix_commerce_order_items_pet_id',table_name='commerce_order_items')
    op.drop_index('ix_commerce_order_items_product_id',table_name='commerce_order_items')
    op.drop_index('ix_commerce_order_items_order_id',table_name='commerce_order_items')
    op.drop_table('commerce_order_items')
    op.drop_index('ix_commerce_orders_status',table_name='commerce_orders')
    op.drop_index('ix_commerce_orders_pet_id',table_name='commerce_orders')
    op.drop_index('ix_commerce_orders_user_id',table_name='commerce_orders')
    op.drop_table('commerce_orders')
    op.drop_index('ix_commerce_products_event_id',table_name='commerce_products')
    op.drop_index('ix_commerce_products_status',table_name='commerce_products')
    op.drop_index('ix_commerce_products_product_type',table_name='commerce_products')
    op.drop_table('commerce_products')
