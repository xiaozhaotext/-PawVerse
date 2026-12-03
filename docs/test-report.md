# V0.1 测试报告

日期：2026-12-03。环境：Windows、Python 3.12.10、Node 24.20.0。依赖从本机缓存离线恢复，已生成精确 lock；没有通过关闭权限检查获取网络访问。

| 检查 | 结果 | 范围 |
|---|---|---|
| Python 编译 | 通过 | 后端、脚本、测试 |
| 业务与媒体集成测试 | 8 通过 | scrypt、会话失效、用户隔离、级联删除、任务去重/处理、衣橱、图片校验、GLB校验、媒体隔离、模型版本 |
| 数据库迁移往返 | 通过 | upgrade → downgrade → upgrade；17 业务表 + 迁移表，外键检查 |
| 前端请求单元测试 | 3 通过 | JSON、multipart 边界、服务端错误展示 |
| Vue TypeScript 检查 | 通过 | vue-tsc --noEmit |
| 前端生产构建 | 通过 | Vite 6.4.6，55 模块，Three.js 页面懒加载 |
| 原创 GLB 文件 | 通过结构校验 | 猫 316916 字节，狗 352708 字节；各包含 1 个动画 |
| HTTP TestClient 测试 | 环境阻塞，未完成 | Python Windows socketpair 在 accept 阻塞，已停止挂起测试 |
| 启动器/本地 uvicorn | 未完成运行验收 | 同上；没有运行成功的声明 |
| 真实浏览器流程和截图 | 未完成 | 脚本已编写，GitHub Windows CI 可执行并保存真实截图；不提供伪造截图 |
| 云视觉 / 云3D / S3 / PostgreSQL | 未接入/未验收 | UI/API 明确说明 |

业务与媒体集成测试直接调用业务函数并使用真实 SQLite、真实文件和图片解码，**不能替代 HTTP、WebGL、浏览器点击验收**。测试客户端失败原因经 Python faulthandler 定位在创建事件循环时的 socketpair，不是已证明业务链路通过。

复现命令：
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_business.py tests/test_media.py -q
.\.venv\Scripts\python.exe scripts/check_migration.py
cd frontend
npm test
npm run build
```

在普通 Windows 环境/CI 必须继续执行 `python -m pytest tests -q` 和 `python tests/browser_e2e.py`。验收脚本覆盖注册→建宠物→照片→预制任务→家园 WebGL→互动→作品→衣橱→回忆→移动端→重新登录。结果落地后才能将本报告的未完成项目改成通过。

已知限制：未读取旧 ZIP；无云端照片识别/还原；预制资产精度为基础版；外部模型无自动骨骼适配；单 worker；无公网生产加固与配额；截图验收尚缺。当前是研发底座，不是正式运营版。

## V0.1 Windows CI 补充验收
本报告记录的是开发机本地 HTTP/浏览器环境限制；随后基于 V0.1 基线提交 `11b1c599` 的 GitHub Windows Actions 运行 `47026858185` 已全部通过（Python 后端、迁移、前端测试与构建、Chromium 浏览器验收），并成功生成 `pawverse-browser-evidence` 截图产物。因此 V0.1 的 Windows CI 验收已完成。该结论不等同于公网生产部署、云端 AI/3D 服务或多用户并发生产验收。
