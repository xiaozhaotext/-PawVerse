"""Add photo evidence and exact meter totals to online marathon records."""
from alembic import op
import sqlalchemy as sa

revision='0008'
down_revision='0007'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('marathon_checkins') as batch:
        batch.add_column(sa.Column('photo_id',sa.String(36),nullable=True))
        batch.create_foreign_key('fk_marathon_checkins_photo_id','pet_photos',['photo_id'],['id'],ondelete='SET NULL')
    op.create_index('ix_marathon_checkins_photo_id','marathon_checkins',['photo_id'])
    with op.batch_alter_table('marathon_completions') as batch:
        batch.add_column(sa.Column('completed_m',sa.Integer(),nullable=False,server_default='0'))
    op.execute("""
        UPDATE marathon_completions
        SET completed_m = (
            SELECT COALESCE(SUM(mc.distance_m), 0)
            FROM marathon_checkins mc
            JOIN marathon_participants mp ON mp.id = mc.participant_id
            WHERE mp.id = marathon_completions.participant_id
        )
    """)

def downgrade():
    op.drop_index('ix_marathon_checkins_photo_id',table_name='marathon_checkins')
    with op.batch_alter_table('marathon_checkins') as batch:
        batch.drop_constraint('fk_marathon_checkins_photo_id',type_='foreignkey')
        batch.drop_column('photo_id')
    with op.batch_alter_table('marathon_completions') as batch:
        batch.drop_column('completed_m')
