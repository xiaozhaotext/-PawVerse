# PawVerse Windows EXE 打包

## 交付方式
采用 PyInstaller onedir（目录式）桌面包，而不是单文件 EXE。PawVerse.exe 需要与 _internal/ 目录及 assets/、backend/、frontend/ 资源目录放在一起。发布时将整个 PawVerse/ 文件夹压缩成 ZIP 分享。用户电脑无需预装 Python、Node.js 或 Docker。

## 构建
在 Windows 10/11 x64、Python 3.12 环境中执行：
1. python -m pip install -r backend/requirements.lock.txt -r packaging/requirements-build.txt
2. cd frontend && npm ci && npm run build && cd ..
3. 运行下方 PyInstaller 命令（CI 工作流会自动执行并上传 ZIP）。

```powershell
pyinstaller --noconfirm --clean --onedir --name PawVerse --console --paths backend `
  --collect-all sqlalchemy --collect-all alembic --collect-all uvicorn `
  --collect-all fastapi --collect-all pydantic --collect-all starlette `
  --collect-all multipart --collect-all PIL `
  --add-data "backend/migrations;backend/migrations" `
  --add-data "backend/alembic.ini;backend/alembic.ini" `
  --add-data "frontend/dist;frontend/dist" `
  --add-data "assets;assets" `
  scripts/desktop_launcher.py
```

## 数据与隐私
用户数据默认写入当前 Windows 用户的 %LOCALAPPDATA%/PawVerse/storage，不写入安装目录。每台电脑本地独立存储。分享 ZIP 不包含开发者数据库、账号或用户数据。应用只监听 127.0.0.1，不会自动对局域网或公网开放。

## 发布验收
EXE 包必须在干净 Windows 10/11 x64 runner 上完成启动、健康检查、数据库迁移、注册/登录、宠物创建、照片上传、重启后数据保留和退出测试后，才可发布。GitHub Actions 的 ZIP 是构建产物，不等于已经完成目标用户电脑上的真实验收。