"""Stop PawVerse before running. Snapshot SQLite consistently and copy private media."""
import sqlite3, zipfile, json, socket
from datetime import datetime
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
STORAGE=ROOT/'storage'
def backup():
    out=ROOT/'backups';out.mkdir(exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
    snapshot=out/('snapshot-'+stamp+'.db')
    source=STORAGE/'pawverse.db'
    if not source.exists():raise SystemExit('No database to back up')
    with closing(sqlite3.connect(source)) as src,closing(sqlite3.connect(snapshot)) as dst:src.backup(dst)
    target=out/('PawVerse-'+stamp+'.zip')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        z.write(snapshot,'storage/pawverse.db')
        for p in STORAGE.iterdir():
            if p.is_file() and p.suffix in ('.png','.glb'):z.write(p,'storage/'+p.name)
        z.writestr('manifest.json',json.dumps({'schema':'0001','created_at':stamp,'restore':'Stop app; back up existing storage; extract this storage directory; restart.'}))
    snapshot.unlink();print(target)
if __name__=='__main__':backup()
