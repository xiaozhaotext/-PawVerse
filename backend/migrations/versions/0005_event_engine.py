"""Reusable event engine, SOP stages and watermark attribution."""
from alembic import op
import sqlalchemy as sa
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('event_templates',sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('name',sa.String(100),nullable=False),sa.Column('category',sa.String(40),nullable=False),sa.Column('duration_days',sa.Integer(),nullable=False),sa.Column('stages_json',sa.Text(),nullable=False),sa.Column('watermark_enabled',sa.Boolean(),nullable=False,server_default=sa.true()),sa.Column('is_active',sa.Boolean(),nullable=False,server_default=sa.true()))
    op.create_table('events',sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('template_id',sa.String(36),sa.ForeignKey('event_templates.id',ondelete='SET NULL')),sa.Column('title',sa.String(120),nullable=False),sa.Column('description',sa.Text(),nullable=False),sa.Column('status',sa.String(24),nullable=False),sa.Column('starts_at',sa.DateTime(),nullable=False),sa.Column('ends_at',sa.DateTime(),nullable=False),sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL')))
    op.create_index('ix_events_template_id','events',['template_id']);op.create_index('ix_events_status','events',['status'])
    op.create_table('event_stages',sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),sa.Column('stage_key',sa.String(32),nullable=False),sa.Column('label',sa.String(80),nullable=False),sa.Column('starts_at',sa.DateTime(),nullable=False),sa.Column('ends_at',sa.DateTime(),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.UniqueConstraint('event_id','stage_key',name='uq_event_stage_key'))
    op.create_index('ix_event_stages_event_id','event_stages',['event_id'])
    op.create_table('event_watermarks',sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),sa.Column('code',sa.String(32),nullable=False,unique=True),sa.Column('owner_user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('target_url',sa.String(500),nullable=False),sa.Column('is_active',sa.Boolean(),nullable=False,server_default=sa.true()))
    op.create_index('ix_event_watermarks_event_id','event_watermarks',['event_id']);op.create_index('ix_event_watermarks_code','event_watermarks',['code']);op.create_index('ix_event_watermarks_owner_user_id','event_watermarks',['owner_user_id'])
    op.create_table('event_attributions',sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),sa.Column('watermark_id',sa.String(36),sa.ForeignKey('event_watermarks.id',ondelete='CASCADE'),nullable=False),sa.Column('action',sa.String(24),nullable=False),sa.Column('idempotency_key',sa.String(64),nullable=False),sa.Column('occurred_at',sa.DateTime(),nullable=False),sa.UniqueConstraint('watermark_id','idempotency_key',name='uq_event_attribution_idempotency'))
    op.create_index('ix_event_attributions_event_id','event_attributions',['event_id']);op.create_index('ix_event_attributions_watermark_id','event_attributions',['watermark_id'])

def downgrade():
    op.drop_table('event_attributions');op.drop_table('event_watermarks');op.drop_table('event_stages');op.drop_table('events');op.drop_table('event_templates')
