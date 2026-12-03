"""Classify pageants separately while reusing the generic event and challenge records."""
from alembic import op
import sqlalchemy as sa

revision='0009'
down_revision='0008'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('challenges') as batch:
        batch.add_column(sa.Column('kind',sa.String(24),nullable=False,server_default='community'))
    op.create_index('ix_challenges_kind','challenges',['kind'])

def downgrade():
    op.drop_index('ix_challenges_kind',table_name='challenges')
    with op.batch_alter_table('challenges') as batch:
        batch.drop_column('kind')
