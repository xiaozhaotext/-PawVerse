"""Persist user carts; orders continue using the shared commerce domain."""
from alembic import op
import sqlalchemy as sa

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('commerce_cart_items',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('commerce_products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.UniqueConstraint('user_id', 'product_id', name='uq_cart_user_product'),
        sa.CheckConstraint('quantity >= 1 AND quantity <= 20', name='ck_cart_quantity'))
    op.create_index('ix_commerce_cart_items_user_id', 'commerce_cart_items', ['user_id'])


def downgrade():
    op.drop_index('ix_commerce_cart_items_user_id', table_name='commerce_cart_items')
    op.drop_table('commerce_cart_items')
