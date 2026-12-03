"""Create consent-based memorial service lead records (no memorial pages or funeral services)."""
from alembic import op
import sqlalchemy as sa

revision='0012'
down_revision='0011'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table(
        'memorial_service_leads',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('pet_id',sa.String(36),sa.ForeignKey('pets.id',ondelete='SET NULL'),nullable=True),
        sa.Column('contact_name',sa.String(80),nullable=False),
        sa.Column('phone',sa.String(32),nullable=False),
        sa.Column('city',sa.String(80),nullable=False),
        sa.Column('intent_type',sa.String(32),nullable=False),
        sa.Column('budget_range',sa.String(40),nullable=False,server_default=''),
        sa.Column('preferred_contact_time',sa.String(80),nullable=False,server_default=''),
        sa.Column('message',sa.Text(),nullable=False,server_default=''),
        sa.Column('source',sa.String(80),nullable=False,server_default='memorial_service_interest'),
        sa.Column('consent_at',sa.DateTime(),nullable=False),
        sa.Column('consent_withdrawn_at',sa.DateTime(),nullable=True),
        sa.Column('status',sa.String(24),nullable=False,server_default='pending'),
        sa.Column('assigned_to',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True)
    )
    op.create_index('ix_memorial_service_leads_user_id','memorial_service_leads',['user_id'])
    op.create_index('ix_memorial_service_leads_pet_id','memorial_service_leads',['pet_id'])
    op.create_index('ix_memorial_service_leads_status','memorial_service_leads',['status'])
    op.create_index('ix_memorial_service_leads_assigned_to','memorial_service_leads',['assigned_to'])
    op.create_table(
        'memorial_lead_followups',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('lead_id',sa.String(36),sa.ForeignKey('memorial_service_leads.id',ondelete='CASCADE'),nullable=False),
        sa.Column('actor_user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
        sa.Column('note',sa.Text(),nullable=False),
        sa.Column('status',sa.String(24),nullable=False,server_default='')
    )
    op.create_index('ix_memorial_lead_followups_lead_id','memorial_lead_followups',['lead_id'])

def downgrade():
    op.drop_index('ix_memorial_lead_followups_lead_id',table_name='memorial_lead_followups')
    op.drop_table('memorial_lead_followups')
    op.drop_index('ix_memorial_service_leads_assigned_to',table_name='memorial_service_leads')
    op.drop_index('ix_memorial_service_leads_status',table_name='memorial_service_leads')
    op.drop_index('ix_memorial_service_leads_pet_id',table_name='memorial_service_leads')
    op.drop_index('ix_memorial_service_leads_user_id',table_name='memorial_service_leads')
    op.drop_table('memorial_service_leads')
