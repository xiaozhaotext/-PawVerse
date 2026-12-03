"""PawVerse desktop runtime entry point (PyInstaller onedir build)."""
import os, sys, threading, time, webbrowser
from pathlib import Path

def app_root():
    if getattr(sys,'frozen',False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]

ROOT=app_root()
os.chdir(ROOT)
os.environ.setdefault('PAW_STORAGE',str(Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'PawVerse'/'storage'))
Path(os.environ['PAW_STORAGE']).mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'backend'))

def main():
    from alembic.config import Config
    from alembic import command
    from app.main import app
    import uvicorn
    import socket
    host,port='127.0.0.1',8766
    with socket.socket() as sock:
        if sock.connect_ex((host,port))==0:
            import urllib.request
            try:
                with urllib.request.urlopen(f'http://{host}:{port}/api/health',timeout=2) as response:
                    if response.status==200:
                        webbrowser.open(f'http://{host}:{port}')
                        return
            except Exception:
                raise RuntimeError('8766 端口已被其他程序占用。请关闭冲突程序后重试。')
    config=Config(str(ROOT/'backend'/'alembic.ini'))
    command.upgrade(config,'head')
    def open_browser():
        import urllib.request
        for _ in range(40):
            try:
                urllib.request.urlopen(f'http://{host}:{port}/api/health',timeout=1).close()
                webbrowser.open(f'http://{host}:{port}')
                return
            except Exception:
                time.sleep(.5)
    threading.Thread(target=open_browser,daemon=True).start()
    print('PawVerse 正在运行。按 Ctrl+C 可停止服务。')
    uvicorn.run(app,host=host,port=port,log_level='info')

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('PawVerse 已停止。')
    except Exception as exc:
        print(f'PawVerse 启动失败：{exc}')
        input('按回车键退出...')
        raise
