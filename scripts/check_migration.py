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
run('upgrade','head')
with sqlite3.connect(db_path) as db:
    tables=len(db.execute("select name from sqlite_master where type='table'").fetchall())
    assert tables==22, f'expected 21 business tables + alembic_version, got {tables}'
    assert {'role','is_active'} <= {row[1] for row in db.execute('pragma table_info(users)')}
    assert db.execute("select count(*) from sqlite_master where type='index' and name='uq_users_single_super_admin'").fetchone()[0]==1
    assert not db.execute('pragma foreign_key_check').fetchall()
    assert db.execute('select count(*) from pet_outfits').fetchone()[0]==3
    db.execute("insert into users (id,created_at,email,name,password_hash,role,is_active) values (?,?,?,?,?,?,?)",('migration-owner','2026-01-01 00:00:00','owner@example.com','Owner','hash','super_admin',1))
    db.commit()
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
