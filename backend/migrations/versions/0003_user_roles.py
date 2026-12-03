"""Add persistent user roles for first-admin bootstrap."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('users', sa.Column('role', sa.String(length=24), nullable=False, server_default='user'))
    op.add_column('users', sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()))
    op.create_index(
        'uq_users_single_super_admin', 'users', ['role'], unique=True,
        sqlite_where=sa.text("role = 'super_admin'"),
        postgresql_where=sa.text("role = 'super_admin'"),
    )

def downgrade():
    op.drop_index('uq_users_single_super_admin', table_name='users')
    op.drop_column('users', 'is_active')
    op.drop_column('users', 'role')
