"""Create snapshot-backed memorial pages and visitor interactions."""
from alembic import op
import sqlalchemy as sa

revision='0013'
down_revision='0012'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table(
        'memorial_pages',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='SET NULL'),nullable=True),
        sa.Column('owner_user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('pet_name',sa.String(80),nullable=False),
        sa.Column('pet_species',sa.String(10),nullable=False),
        sa.Column('pet_birthday',sa.String(10),nullable=False,server_default=''),
        sa.Column('memorial_text',sa.Text(),nullable=False,server_default=''),
        sa.Column('visibility',sa.String(16),nullable=False,server_default='private'),
        sa.Column('share_token',sa.String(64),nullable=False,unique=True),
        sa.Column('timeline_json',sa.Text(),nullable=False,server_default='[]'),
        sa.Column('generated_at',sa.DateTime(),nullable=False),
        sa.Column('preserved_after_pet_delete',sa.Boolean(),nullable=False,server_default=sa.false())
    )
    op.create_index('ix_memorial_pages_pet_id','memorial_pages',['pet_id'],unique=True)
    op.create_index('ix_memorial_pages_owner_user_id','memorial_pages',['owner_user_id'])
    op.create_index('ix_memorial_pages_visibility','memorial_pages',['visibility'])
    op.create_index('ix_memorial_pages_share_token','memorial_pages',['share_token'],unique=True)
    op.create_table(
        'memorial_interactions',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('page_id',sa.String(36),sa.ForeignKey('memorial_pages.id',ondelete='CASCADE'),nullable=False),
        sa.Column('kind',sa.String(12),nullable=False),
        sa.Column('visitor_key',sa.String(64),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
        sa.UniqueConstraint('page_id','kind','visitor_key',name='uq_memorial_interaction_visitor')
    )
    op.create_index('ix_memorial_interactions_page_id','memorial_interactions',['page_id'])
    op.create_index('ix_memorial_interactions_user_id','memorial_interactions',['user_id'])

def downgrade():
    op.drop_index('ix_memorial_interactions_user_id',table_name='memorial_interactions')
    op.drop_index('ix_memorial_interactions_page_id',table_name='memorial_interactions')
    op.drop_table('memorial_interactions')
    op.drop_index('ix_memorial_pages_share_token',table_name='memorial_pages')
    op.drop_index('ix_memorial_pages_visibility',table_name='memorial_pages')
    op.drop_index('ix_memorial_pages_owner_user_id',table_name='memorial_pages')
    op.drop_index('ix_memorial_pages_pet_id',table_name='memorial_pages')
    op.drop_table('memorial_pages')
