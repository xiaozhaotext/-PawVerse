"""Windows bootstrap: fixed dependencies, migrations, build, one local service."""
import os, sys, subprocess, shutil, socket, webbrowser, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
PY=ROOT/'.venv'/'Scripts'/'python.exe' if os.name=='nt' else ROOT/'.venv'/'bin'/'python'
def run(args,cwd=ROOT):
    subprocess.run([str(a) for a in args],cwd=cwd,check=True)
def main():
    entry_path = '/admin' if '--local-admin' in sys.argv else '/'
    if sys.version_info<(3,12):raise RuntimeError('Python 3.12+ required')
    # Existing instance is detected before doing installation or starting another worker.
    with socket.socket() as sock:
        sock.settimeout(1)
        if sock.connect_ex(('127.0.0.1',8766))==0:
            import urllib.request,json
            try:
                with urllib.request.urlopen('http://127.0.0.1:8766/api/health',timeout=2) as r:health=json.load(r)
                if health.get('app')=='pawverse':webbrowser.open('http://127.0.0.1:8766' + entry_path);return
            except Exception:pass
            raise RuntimeError('Port 8766 is occupied. Stop the conflicting service before starting PawVerse.')
    if not PY.exists():run([sys.executable,'-m','venv','--without-pip','.venv'])
    check=subprocess.run([str(PY),'-c','import fastapi,sqlalchemy,alembic,PIL'],capture_output=True)
    if check.returncode:
        lock=ROOT/'backend'/'requirements.lock.txt'
        req=lock if lock.exists() else ROOT/'backend'/'requirements.txt'
        wheel=ROOT/'.wheel-cache'
        args=[sys.executable,'-m','pip','--python',str(PY),'install']
        if wheel.exists():args+=['--no-index','--find-links',str(wheel)]
        run(args+['-r',str(req)])
    from frontend_build import ensure_frontend
    npm=shutil.which('npm.cmd' if os.name=='nt' else 'npm')
    ensure_frontend(ROOT/'frontend',npm,run)
    run([PY,'-m','alembic','-c','backend/alembic.ini','upgrade','head'])
    if '--local-admin' in sys.argv:
        run([PY, ROOT/'scripts'/'init_local_admin.py'])
    def open_when_ready():
        import time,urllib.request
        for _ in range(30):
            try:
                urllib.request.urlopen('http://127.0.0.1:8766/api/health',timeout=1).close();webbrowser.open('http://127.0.0.1:8766' + entry_path);return
            except Exception:time.sleep(1)
    threading.Thread(target=open_when_ready,daemon=True).start()
    run([PY,'-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8766'])
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('PawVerse:',e);sys.exit(1)
