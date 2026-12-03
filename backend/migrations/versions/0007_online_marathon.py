"""P2 online marathon registration, daily check-ins and completion certificates."""
from alembic import op
import sqlalchemy as sa

revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('marathons',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False,unique=True),
        sa.Column('title',sa.String(120),nullable=False),
        sa.Column('description',sa.Text(),nullable=False,server_default=''),
        sa.Column('target_km',sa.Integer(),nullable=False),
        sa.Column('starts_at',sa.DateTime(),nullable=False),
        sa.Column('ends_at',sa.DateTime(),nullable=False),
        sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL')))
    op.create_index('ix_marathons_event_id','marathons',['event_id'],unique=True)
    op.create_table('marathon_participants',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('marathon_id',sa.String(36),sa.ForeignKey('marathons.id',ondelete='CASCADE'),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='CASCADE'),nullable=False),
        sa.Column('status',sa.String(20),nullable=False,server_default='registered'),
        sa.UniqueConstraint('marathon_id','user_id',name='uq_marathon_participant_user'))
    for col in ('marathon_id','user_id','pet_id'):
        op.create_index('ix_marathon_participants_'+col,'marathon_participants',[col])
    op.create_table('marathon_checkins',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('participant_id',sa.String(36),sa.ForeignKey('marathon_participants.id',ondelete='CASCADE'),nullable=False),
        sa.Column('checkin_date',sa.String(10),nullable=False),
        sa.Column('distance_m',sa.Integer(),nullable=False),
        sa.Column('source',sa.String(24),nullable=False,server_default='manual'),
        sa.Column('note',sa.String(300),nullable=False,server_default=''),
        sa.UniqueConstraint('participant_id','checkin_date',name='uq_marathon_checkin_day'))
    op.create_index('ix_marathon_checkins_participant_id','marathon_checkins',['participant_id'])
    op.create_table('marathon_completions',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('participant_id',sa.String(36),sa.ForeignKey('marathon_participants.id',ondelete='CASCADE'),nullable=False,unique=True),
        sa.Column('certificate_code',sa.String(32),nullable=False,unique=True),
        sa.Column('completed_km',sa.Integer(),nullable=False))
    op.create_index('ix_marathon_completions_participant_id','marathon_completions',['participant_id'],unique=True)
    op.create_index('ix_marathon_completions_certificate_code','marathon_completions',['certificate_code'],unique=True)

def downgrade():
    op.drop_index('ix_marathon_completions_certificate_code',table_name='marathon_completions')
    op.drop_index('ix_marathon_completions_participant_id',table_name='marathon_completions')
    op.drop_table('marathon_completions')
    op.drop_index('ix_marathon_checkins_participant_id',table_name='marathon_checkins')
    op.drop_table('marathon_checkins')
    op.drop_index('ix_marathon_participants_pet_id',table_name='marathon_participants')
    op.drop_index('ix_marathon_participants_user_id',table_name='marathon_participants')
    op.drop_index('ix_marathon_participants_marathon_id',table_name='marathon_participants')
    op.drop_table('marathon_participants')
    op.drop_index('ix_marathons_event_id',table_name='marathons')
    op.drop_table('marathons')
