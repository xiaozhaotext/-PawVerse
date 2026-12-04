import os,sys,subprocess,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
data=ROOT/'.test-data'/'migration';data.mkdir(parents=True,exist_ok=True)
db_path=data/'migration.db'
if db_path.exists(): db_path.unlink()
os.environ['DATABASE_URL']='sqlite:///'+str(db_path)
os.environ.pop('PAW_STORAGE',None)
cmd=[sys.executable,'-m','alembic','-c',str(ROOT/'backend/alembic.ini')]
def run(*args):
    subprocess.run(cmd+list(args),check=True,cwd=ROOT)
run('upgrade','0005')
with sqlite3.connect(db_path) as db:
    db.execute("insert into users (id,created_at,email,name,password_hash,role,is_active) values (?,?,?,?,?,?,?)",('migration-owner','2026-01-01 00:00:00','owner@example.com','Owner','hash','super_admin',1))
    db.execute("insert into challenges (id,created_at,title,description,rules,starts_at,ends_at,status,created_by) values (?,?,?,?,?,?,?,?,?)",('legacy-challenge','2026-01-01 00:00:00','旧穿搭挑战','旧描述','旧规则','2026-01-02T00:00:00+00:00','2026-01-16T00:00:00+00:00','active','migration-owner'))
    db.commit()
run('upgrade','head')
with sqlite3.connect(db_path) as db:
    tables=len(db.execute("select name from sqlite_master where type='table'").fetchall())
    assert tables==47, f'expected 46 business tables + alembic_version, got {tables}'
    assert db.execute("select count(*) from sqlite_master where type='table' and name='commerce_cart_items'").fetchone()[0] == 1
    assert {'role','is_active'} <= {row[1] for row in db.execute('pragma table_info(users)')}
    assert db.execute("select count(*) from sqlite_master where type='index' and name='uq_users_single_super_admin'").fetchone()[0]==1
    assert not db.execute('pragma foreign_key_check').fetchall()
    assert db.execute('select count(*) from pet_outfits').fetchone()[0]==3
    legacy=db.execute('select id,status from events where legacy_challenge_id=?',('legacy-challenge',)).fetchone()
    assert legacy and legacy[1]=='ongoing', f'legacy challenge not migrated: {legacy}'
    assert db.execute('select count(*) from event_stages where event_id=?',(legacy[0],)).fetchone()[0]==4
    assert db.execute('select title from challenges where id=?',('legacy-challenge',)).fetchone()[0]=='旧穿搭挑战'
    challenge_columns={row[1] for row in db.execute('pragma table_info(challenges)')}
    assert {'kind','pageant_group','jury_weight','public_vote_weight'} <= challenge_columns
    assert db.execute("select count(*) from sqlite_master where type='table' and name='pageant_judge_scores'").fetchone()[0]==1
    commerce_tables={'commerce_products','commerce_orders','commerce_order_items','commerce_payments','membership_entitlements','commerce_cps_clicks'}
    actual_commerce={row[0] for row in db.execute("select name from sqlite_master where type='table'")}
    assert commerce_tables <= actual_commerce
    memorial_tables={'memorial_service_leads','memorial_lead_followups','memorial_pages','memorial_interactions'}
    actual_tables={row[0] for row in db.execute("select name from sqlite_master where type='table'")}
    assert memorial_tables <= actual_tables
    assert not db.execute('pragma foreign_key_check').fetchall()
run('downgrade','0002')
with sqlite3.connect(db_path) as db:
    assert db.execute("select email from users where id='migration-owner'").fetchone()[0]=='owner@example.com', 'existing account data was lost on P0 downgrade'
    assert 'role' not in {row[1] for row in db.execute('pragma table_info(users)')}
run('upgrade','head')
with sqlite3.connect(db_path) as db:
    row=db.execute("select role,is_active from users where id='migration-owner'").fetchone()
    assert row==('user',1), f'P0 re-upgrade defaults incorrect: {row}'
run('downgrade','base')
run('upgrade','head')
print('Migration upgrade / P0 downgrade preserving users / re-upgrade / full rollback / clean upgrade: PASS')
