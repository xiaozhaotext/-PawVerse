# Windows 启动排错
- 双击根目录 start.bat，保持启动窗口打开。默认 http://127.0.0.1:8766，避免已有 GEO 的 8765 端口。
- 需要 Python 3.12 与 Node.js 22.12+。初次安装需要网络；源码交付包含前端构建产物时，无需再次安装前端依赖。
- 若 venv 的 ensurepip 失败，可在项目目录运行 `python -m pip --python .venv/Scripts/python.exe install -r backend/requirements.lock.txt`。
- 若端口被占用，启动器会报错；不会终止其他软件的进程。
- GLB 无法显示：检查浏览器 WebGL、模型是否自包含；不能有远程纹理或外部 buffer；最大 20MB。不支持的模型应转换后重试。
- 当前工作执行沙箱会阻塞 Python socketpair；pytest HTTP 套件和本地服务器可能无法启动。这是本次验收限制，不等于目标 Windows 原生环境不支持。完整验收命令见测试报告。
