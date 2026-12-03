import os,sys,subprocess,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
data=ROOT/'.test-data'/'migration';data.mkdir(parents=True,exist_ok=True)
os.environ['DATABASE_URL']='sqlite:///'+str(data/'migration.db')
cmd=[sys.executable,'-m','alembic','-c',str(ROOT/'backend/alembic.ini')]
subprocess.run(cmd+['upgrade','head'],check=True,cwd=ROOT)
with sqlite3.connect(data/'migration.db') as db:
    assert len(db.execute("select name from sqlite_master where type='table'").fetchall())==22
    assert {'role','is_active'} <= {row[1] for row in db.execute('pragma table_info(users)')}
    assert db.execute("select count(*) from sqlite_master where type='index' and name='uq_users_single_super_admin'").fetchone()[0]==1
    assert not db.execute('pragma foreign_key_check').fetchall()
    assert db.execute('select count(*) from pet_outfits').fetchone()[0]==3
subprocess.run(cmd+['downgrade','base'],check=True,cwd=ROOT)
subprocess.run(cmd+['upgrade','head'],check=True,cwd=ROOT)
print('Migration upgrade / downgrade / upgrade: PASS; 21 business tables + alembic_version')
