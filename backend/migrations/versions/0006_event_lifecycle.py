"""P1 event state machine, challenge migration, exposure assists and award records."""
from alembic import op
import sqlalchemy as sa
import uuid
from datetime import datetime, timezone

revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None

def _date(value):
    if not value: return None
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.tzinfo: parsed=parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed

def upgrade():
    # SQLite cannot ALTER TABLE ADD COLUMN with a foreign-key constraint.
    # Batch mode rebuilds the table while preserving existing event rows and constraints.
    with op.batch_alter_table('events') as batch:
        batch.add_column(sa.Column('legacy_challenge_id',sa.String(36),sa.ForeignKey('challenges.id',name='fk_events_legacy_challenge_id',ondelete='SET NULL'),nullable=True))
    op.create_index('ix_events_legacy_challenge_id','events',['legacy_challenge_id'],unique=True)
    for name in ('signup_starts_at','signup_ends_at','voting_starts_at','voting_ends_at'):
        op.add_column('events',sa.Column(name,sa.DateTime(),nullable=True))
    op.add_column('challenge_votes',sa.Column('device_hash',sa.String(64),nullable=True))
    op.create_index('ix_challenge_votes_device_hash','challenge_votes',['device_hash'])
    op.create_index('uq_challenge_vote_device','challenge_votes',['challenge_id','device_hash'],unique=True,sqlite_where=sa.text('device_hash IS NOT NULL'),postgresql_where=sa.text('device_hash IS NOT NULL'))
    op.create_table('event_transitions',
        sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),
        sa.Column('from_status',sa.String(32),nullable=False),sa.Column('to_status',sa.String(32),nullable=False),
        sa.Column('actor_user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL')),
        sa.Column('note',sa.String(300),nullable=False,server_default=''))
    op.create_index('ix_event_transitions_event_id','event_transitions',['event_id'])
    op.create_table('challenge_assists',
        sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('challenge_id',sa.String(36),sa.ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False),
        sa.Column('entry_id',sa.String(36),sa.ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False),
        sa.Column('user_id',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL')),
        sa.Column('device_hash',sa.String(64),nullable=False),
        sa.UniqueConstraint('challenge_id','entry_id','device_hash',name='uq_challenge_assist_device'))
    op.create_index('ix_challenge_assists_challenge_id','challenge_assists',['challenge_id'])
    op.create_index('ix_challenge_assists_entry_id','challenge_assists',['entry_id'])
    op.create_index('ix_challenge_assists_user_id','challenge_assists',['user_id'])
    op.create_table('event_awards',
        sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),
        sa.Column('challenge_entry_id',sa.String(36),sa.ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False,unique=True),
        sa.Column('label',sa.String(80),nullable=False),sa.Column('awarded_by',sa.String(36),sa.ForeignKey('users.id',ondelete='SET NULL')))
    op.create_index('ix_event_awards_event_id','event_awards',['event_id'])
    op.create_table('work_event_tags',
        sa.Column('id',sa.String(36),primary_key=True),sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('work_id',sa.String(36),sa.ForeignKey('works.id',ondelete='CASCADE'),nullable=False),
        sa.Column('event_id',sa.String(36),sa.ForeignKey('events.id',ondelete='CASCADE'),nullable=False),
        sa.Column('tag',sa.String(120),nullable=False),sa.UniqueConstraint('work_id','event_id',name='uq_work_event_tag'))
    op.create_index('ix_work_event_tags_work_id','work_event_tags',['work_id'])
    op.create_index('ix_work_event_tags_event_id','work_event_tags',['event_id'])

    bind=op.get_bind()
    template_id=str(uuid.uuid4())
    bind.execute(sa.text("INSERT INTO event_templates (id,created_at,name,category,duration_days,stages_json,watermark_enabled,is_active) VALUES (:id,:created,'首场穿搭挑战模板','community',14,:stages,1,1)"),
      {'id':template_id,'created':datetime.now(timezone.utc).replace(tzinfo=None),'stages':'[{"key":"warmup","label":"预热报名","start_day":0,"end_day":3},{"key":"collection","label":"作品征集","start_day":3,"end_day":7},{"key":"amplification","label":"投票扩散","start_day":7,"end_day":11},{"key":"wrapup","label":"颁奖入库复盘","start_day":11,"end_day":14}]'})
    # Older P1 preview rows used 'published'; normalize them into the new explicit lifecycle.
    published=bind.execute(sa.text("SELECT id,created_at FROM events WHERE status='published'")).mappings().all()
    for row in published:
        bind.execute(sa.text("UPDATE events SET status='signup_open' WHERE id=:id"),{'id':row['id']})
        bind.execute(sa.text("INSERT INTO event_transitions (id,created_at,event_id,from_status,to_status,actor_user_id,note) VALUES (:id,:created,:event,'draft','signup_open',NULL,'迁移兼容旧版已发布活动')"),
          {'id':str(uuid.uuid4()),'created':row['created_at'],'event':row['id']})
    challenges=bind.execute(sa.text("SELECT id,created_at,title,description,status,starts_at,ends_at,created_by FROM challenges")).mappings().all()
    for ch in challenges:
        start=_date(ch['starts_at']) or _date(str(ch['created_at'])) or datetime.now(timezone.utc).replace(tzinfo=None)
        end=_date(ch['ends_at'])
        if not end or end<=start:end=start+__import__('datetime').timedelta(days=14)
        span=end-start
        s1=start+span*0.15;s2=start+span*0.60;s3=start+span*0.90
        old=ch['status']
        state={'draft':'draft','active':'ongoing','closed':'ended','results_published':'results_published'}.get(old,'draft')
        event_id=str(uuid.uuid4())
        bind.execute(sa.text("""INSERT INTO events
          (id,created_at,template_id,legacy_challenge_id,title,description,status,starts_at,ends_at,created_by,signup_starts_at,signup_ends_at,voting_starts_at,voting_ends_at)
          VALUES (:id,:created,:template,:legacy,:title,:description,:status,:start,:end,:owner,:ss,:se,:vs,:ve)"""),
          {'id':event_id,'created':ch['created_at'],'template':template_id,'legacy':ch['id'],'title':ch['title'],'description':ch['description'] or '',
           'status':state,'start':start,'end':end,'owner':ch['created_by'],'ss':start,'se':s1,'vs':s2,'ve':end})
        cuts=[start,s1,s2,s3,end]
        stage_defs=[('warmup','预热报名'),('collection','作品征集'),('amplification','投票扩散'),('wrapup','颁奖入库复盘')]
        for i,(key,label) in enumerate(stage_defs):
            bind.execute(sa.text("""INSERT INTO event_stages (id,created_at,event_id,stage_key,label,starts_at,ends_at,status)
              VALUES (:id,:created,:event,:key,:label,:start,:end,:status)"""),
              {'id':str(uuid.uuid4()),'created':ch['created_at'],'event':event_id,'key':key,'label':label,'start':cuts[i],'end':cuts[i+1],
               'status':'completed' if state in ('ended','results_published') and i<4 else ('active' if state=='ongoing' and i==1 else 'pending')})

def downgrade():
    op.drop_index('ix_work_event_tags_event_id',table_name='work_event_tags');op.drop_index('ix_work_event_tags_work_id',table_name='work_event_tags');op.drop_table('work_event_tags')
    op.drop_index('ix_event_awards_event_id',table_name='event_awards');op.drop_table('event_awards')
    op.drop_index('ix_challenge_assists_user_id',table_name='challenge_assists');op.drop_index('ix_challenge_assists_entry_id',table_name='challenge_assists');op.drop_index('ix_challenge_assists_challenge_id',table_name='challenge_assists');op.drop_table('challenge_assists')
    op.drop_index('ix_event_transitions_event_id',table_name='event_transitions');op.drop_table('event_transitions')
    op.drop_index('uq_challenge_vote_device',table_name='challenge_votes');op.drop_index('ix_challenge_votes_device_hash',table_name='challenge_votes');op.drop_column('challenge_votes','device_hash')
    for name in ('voting_ends_at','voting_starts_at','signup_ends_at','signup_starts_at'):
        op.drop_column('events',name)
    op.drop_index('ix_events_legacy_challenge_id',table_name='events')
    # SQLite cannot drop a column while its named foreign-key constraint remains.
    with op.batch_alter_table('events') as batch:
        batch.drop_constraint('fk_events_legacy_challenge_id',type_='foreignkey')
        batch.drop_column('legacy_challenge_id')
