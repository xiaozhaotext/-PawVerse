"""PawVerse Windows desktop runtime entry point."""
import os
import sys
import time
import threading
import traceback
import webbrowser
import secrets
from pathlib import Path

def app_root():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parents[1]

ROOT = app_root()
os.chdir(ROOT)
DATA_ROOT = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "PawVerse"
os.environ.setdefault("PAW_STORAGE", str(DATA_ROOT / "storage"))
Path(os.environ["PAW_STORAGE"]).mkdir(parents=True, exist_ok=True)
ADMIN_SETUP_FILE = DATA_ROOT / "admin-setup.txt"
if not ADMIN_SETUP_FILE.exists():
    ADMIN_SETUP_FILE.write_text(secrets.token_urlsafe(32), encoding="utf-8")
LOG_FILE = Path(os.environ["PAW_STORAGE"]) / "startup.log"

def log(message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with LOG_FILE.open("a", encoding="utf-8") as stream:
        stream.write(f"[{stamp}] {message}\n")

def main():
    log(f"Starting PawVerse; root={ROOT}; frozen={getattr(sys, 'frozen', False)}")
    backend_dir = ROOT / "backend"
    if backend_dir.is_dir():
        sys.path.insert(0, str(backend_dir))
    from alembic.config import Config
    from alembic import command
    from app.main import app
    import socket
    import uvicorn

    host, port = "127.0.0.1", 8766
    with socket.socket() as sock:
        if sock.connect_ex((host, port)) == 0:
            import urllib.request
            try:
                with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=2) as response:
                    if response.status == 200:
                        webbrowser.open(f"http://{host}:{port}")
                        return
            except Exception as exc:
                raise RuntimeError("8766 端口已被其他程序占用，请关闭冲突程序后重试。") from exc

    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "migrations").replace("\\", "/"))
    log("Applying database migrations")
    command.upgrade(config, "head")
    log("Database migrations complete")

    def open_browser():
        import urllib.request
        for _ in range(60):
            try:
                with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=1):
                    webbrowser.open(f"http://{host}:{port}")
                    log("Browser opened")
                    return
            except Exception:
                time.sleep(0.5)
        log("Health check timed out; browser not opened")

    threading.Thread(target=open_browser, daemon=True).start()
    log("Starting local API server")
    uvicorn.run(app, host=host, port=port, log_level="info")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("PawVerse stopped by user")
    except Exception:
        details = traceback.format_exc()
        try:
            log(details)
        except Exception:
            pass
        print("PawVerse 启动失败，详细日志位置：" + str(LOG_FILE))
        print(details)
        if sys.stdin and sys.stdin.isatty():
            input("按回车键退出...")
        raise
