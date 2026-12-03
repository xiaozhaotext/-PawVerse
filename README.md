# PawVerse 爪宇宙 · PetVerse

**陪它走过一生。** 粉色、奶油白为主的宠物数字身份与陪伴平台，V0.1 开发底座。

## 当前交付状态
源码、数据库迁移、前端构建、原创预制猫狗、Windows 启动器已经建立。已通过本地业务/媒体测试、前端请求测试、类型检查、构建及迁移往返检查。**当前执行环境阻塞 Python 本地 socketpair；HTTP 与实际浏览器验收仍待完成，不应称为全部验收通过。** GitHub Actions 提供 Windows 完整验收流程与截图产物。

## Windows 启动
1. 安装 Python 3.12 与 Node.js 22.12+（已有可跳过）。
2. 下载仓库 ZIP 并完整解压。
3. 双击 `start.bat`，首次安装依赖需要网络，失败会保留错误窗口。
4. 访问 `http://127.0.0.1:8766`，注册自己的账号。无默认账号、无预填业务数据。
5. 创建宠物 → 上传照片 → 模型管理中建立预制模型 → 进入家园 → 互动、穿戴、拍照 → 查看作品与回忆。

保持启动窗口打开，关闭窗口停止服务。数据保存在 `storage/`，再次启动保留。启动器不会杀死其他项目进程，不使用 Docker 或本地 AI 大模型。

## 已实现与边界
- 注册、登录、退出、HttpOnly 会话、用户数据隔离。
- 唯一 Pet ID、多宠物、档案编辑、级联删除。
- 真实照片上传、内容校验、人工外观记录；云 AI 识别明确未接入。
- 数据库持久化预制模型异步任务、启动恢复、GLB 导入、多版本管理。
- Three.js/GLTFLoader/AnimationMixer、镜头控制、四种基础整体互动动作、截图作品。
- 三色蝴蝶结与穿戴历史、作品上传/下载/删除、成长事件与回忆。
- 个人信息展示、模型完成通知、基础审计。

原创预制猫狗是风格化基础资产，不是高写实照片重建。外部 GLB 的骨骼、服装定位需后续适配。云 3D、S3、PostgreSQL 生产部署尚未完成，不产生付费请求。不包含赛事、商城、纪念馆空页面。

## 工程目录
| 目录 | 职责 |
|---|---|
| frontend/src/api、stores、router | 请求、会话状态、路由守卫 |
| frontend/src/pages、styles | 真实业务页面与粉色设计系统 |
| frontend/src/three | GLB 加载、家园渲染、动画、资源释放 |
| backend/app/api | identity/pets/media/models/companionship 特性模块 |
| backend/app/core.py、security.py | 数据库配置、密码与会话 |
| backend/app/models.py、schemas.py、services.py | 实体、输入约束、文件/任务服务 |
| backend/migrations | 可回滚迁移与冻结 schema |
| assets/pets | 原创猫狗 GLB，内含动画 |
| tests、frontend/tests | 业务、权限、媒体、HTTP、真实浏览器测试 |
| scripts | 启动、备份、迁移检查、模型生成 |
| docs | 架构、ER、API、设计系统、测试报告、下一阶段 |

## 开发与测试
后端：`python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8766`（先安装依赖并迁移）。

前端：`cd frontend` 后 `npm ci`、`npm run dev`；API 代理到 8766。

完整检查：`python -m pytest tests -q`；`python scripts/check_migration.py`；在 frontend 下 `npm test`、`npm run build`。

浏览器：安装 `playwright==1.64.1`，`python -m playwright install chromium`；启动隔离测试数据库的服务后执行 `python tests/browser_e2e.py`。它会创建测试账号与宠物，勿对真实生产数据库运行。截图输出 `docs/screenshots/`。

在线 API：`/docs`。备份：停止服务后 `python scripts/backup.py`。

更多见 [架构](docs/architecture.md)、[数据库 ER](docs/database.md)、[API](docs/api.md)、[设计系统](docs/design-system.md)、[测试报告](docs/test-report.md)、[下一阶段](docs/next-iteration.md)。

## 第二阶段研发进度
正在实现首场社区穿搭挑战闭环：管理员建活动草稿→发布→用户提交已有宠物作品→每人一票且禁止自投→管理员结束活动、设置荣誉并发布结果。后端包含独立数据表与 Alembic 增量迁移，正在补齐 API、前端、跨账号权限和 Windows 浏览器验收。该阶段尚未通过完整 CI 前，不标记为完成。
