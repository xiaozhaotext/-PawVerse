"""Add pageant category groups and configurable jury/public vote weighting."""
from alembic import op
import sqlalchemy as sa

revision='0010'
down_revision='0009'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('challenges') as batch:
        batch.add_column(sa.Column('pageant_group',sa.String(12),nullable=False,server_default='mixed'))
        batch.add_column(sa.Column('jury_weight',sa.Integer(),nullable=False,server_default='70'))
        batch.add_column(sa.Column('public_vote_weight',sa.Integer(),nullable=False,server_default='30'))
    op.create_table(
        'pageant_judge_scores',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('updated_at',sa.DateTime(),nullable=False),
        sa.Column('challenge_id',sa.String(36),sa.ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False),
        sa.Column('entry_id',sa.String(36),sa.ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False),
        sa.Column('judge_user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('score',sa.Integer(),nullable=False),
        sa.Column('comment',sa.String(500),nullable=False,server_default=''),
        sa.UniqueConstraint('entry_id','judge_user_id',name='uq_pageant_judge_entry')
    )
    op.create_index('ix_pageant_judge_scores_challenge_id','pageant_judge_scores',['challenge_id'])
    op.create_index('ix_pageant_judge_scores_entry_id','pageant_judge_scores',['entry_id'])
    op.create_index('ix_pageant_judge_scores_judge_user_id','pageant_judge_scores',['judge_user_id'])

def downgrade():
    op.drop_index('ix_pageant_judge_scores_judge_user_id',table_name='pageant_judge_scores')
    op.drop_index('ix_pageant_judge_scores_entry_id',table_name='pageant_judge_scores')
    op.drop_index('ix_pageant_judge_scores_challenge_id',table_name='pageant_judge_scores')
    op.drop_table('pageant_judge_scores')
    with op.batch_alter_table('challenges') as batch:
        batch.drop_column('public_vote_weight')
        batch.drop_column('jury_weight')
        batch.drop_column('pageant_group')
