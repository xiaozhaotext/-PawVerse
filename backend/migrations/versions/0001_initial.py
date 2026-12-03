"""Initial 17-table foundation; frozen metadata snapshot is in this revision."""
from alembic import op
import sqlalchemy as sa
revision='0001'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    from migrations.schema_v1 import metadata
    metadata.create_all(op.get_bind())
    outfits=metadata.tables['pet_outfits']
    from datetime import datetime
    op.bulk_insert(outfits,[{'id':'mint','created_at':datetime.now(),'name':'薄荷蝴蝶结','color':'#8dbba7'},{'id':'coral','created_at':datetime.now(),'name':'珊瑚蝴蝶结','color':'#dc927c'},{'id':'lilac','created_at':datetime.now(),'name':'丁香蝴蝶结','color':'#b5a6d0'}])
def downgrade():
    from migrations.schema_v1 import metadata
    metadata.drop_all(op.get_bind())
