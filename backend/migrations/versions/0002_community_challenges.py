"""Phase 2 community challenge lifecycle."""
from alembic import op
import sqlalchemy as sa
revision='0002'
down_revision='0001'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table(
        'challenges',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('title',sa.String(100),nullable=False),
        sa.Column('description',sa.Text(),nullable=False,server_default=''),
        sa.Column('rules',sa.Text(),nullable=False,server_default=''),
        sa.Column('starts_at',sa.String(40),nullable=False),
        sa.Column('ends_at',sa.String(40),nullable=False),
        sa.Column('status',sa.String(24),nullable=False,server_default='draft'),
        sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
    )
    op.create_index('ix_challenges_status','challenges',['status'])
    op.create_table(
        'challenge_entries',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('challenge_id',sa.String(36),sa.ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='CASCADE'),nullable=False),
        sa.Column('work_id',sa.String(36),sa.ForeignKey('works.id',ondelete='CASCADE'),nullable=False),
        sa.Column('caption',sa.String(500),nullable=False,server_default=''),
        sa.Column('award_label',sa.String(80),nullable=False,server_default=''),
        sa.UniqueConstraint('challenge_id','user_id',name='uq_challenge_entry_user'),\n        sa.UniqueConstraint('challenge_id','work_id',name='uq_challenge_entry_work'),
    )
    op.create_index('ix_challenge_entries_challenge_id','challenge_entries',['challenge_id'])
    op.create_index('ix_challenge_entries_user_id','challenge_entries',['user_id'])
    op.create_index('ix_challenge_entries_pet_id','challenge_entries',['pet_id'])
    op.create_table(
        'challenge_votes',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('challenge_id',sa.String(36),sa.ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False),
        sa.Column('entry_id',sa.String(36),sa.ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.UniqueConstraint('challenge_id','user_id',name='uq_challenge_vote_user'),
    )
    op.create_index('ix_challenge_votes_challenge_id','challenge_votes',['challenge_id'])
    op.create_index('ix_challenge_votes_entry_id','challenge_votes',['entry_id'])
    op.create_index('ix_challenge_votes_user_id','challenge_votes',['user_id'])

def downgrade():
    op.drop_table('challenge_votes')
    op.drop_table('challenge_entries')
    op.drop_index('ix_challenges_status',table_name='challenges')
    op.drop_table('challenges')
