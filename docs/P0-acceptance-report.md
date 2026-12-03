# PawVerse P0 阶段验收回报

- 阶段：P0 管理员初始化与认证闭环
- 验收状态：**GitHub Actions 全绿，可交 Muse 逐项复核**
- 验收代码基准：`16ecb4a6780484bfaecda9a8cae9fd80dfd5b813`
- PR：[#6 P0: 首次管理员初始化与账号认证闭环](https://github.com/xiaozhaotext/-PawVerse/pull/6)
- CI： [Windows acceptance run #47050766957](https://github.com/xiaozhaotext/-PawVerse/actions/runs/47050766957)

## 一、完成内容

1. 首次启动在数据库不存在 `super_admin` 且未配置管理员邮箱白名单时，生成高熵一次性初始化码，保存在 `%LOCALAPPDATA%\PawVerse\admin-setup.txt`。
2. 已登录用户输入本机初始化码后，首个账号写入数据库 `users.role=super_admin`；初始化成功后删除凭证。
3. 新增数据库部分唯一索引，阻止并发重复领取最高管理员。
4. 启动器每次启动检查数据库；已有最高管理员后不再生成初始化码，并清理残留文件。
5. 新增公开但不泄露敏感信息的初始化状态接口；初始化完成后普通用户侧边栏不显示初始化入口，直接访问后台只显示“管理员初始化已关闭”。
6. 修复管理 API 双重 `/api` 前缀，后台路径统一为 `/api/admin/*`。
7. 新增 `users.is_active`；停用账号时删除其所有会话，后续请求与登录均拒绝；恢复账号同步清理旧版停用配置。禁止通过用户停用功能停用最高管理员或当前管理员。
8. 新增登录后修改密码，校验旧密码并撤销其他设备会话。
9. 新增 Windows 本机一次性密码找回：30 分钟有效、只能使用一次、重置后撤销全部会话。没有配置邮件服务，因此不会伪称已发送邮件。
10. 新增迁移 `0003` 和 `0004`，保留已有用户及业务数据。

## 二、提交记录

主要交付提交：
- `a7302f133f57ec5d3619de1df4b5dfb3966dc9bd` — 用户激活状态
- `bb69de39c3238d39f90d0529b241dbfefe0d5c18` — 角色与单一管理员唯一索引迁移
- `d65f554e58d5b1eecf23b1a320d350a27d95395c` — 管理 API 路由及停用处理
- `fba8cb1c97f3ead1d6f3943ada7550fedb525feb` — 改密与密码找回 API
- `1ad12e67839368408e7189e135702d5f92e22297` — EXE 首次启动凭证与永久关闭
- `b385581c6bd391c5efbd634c00bfc8a5e395fc33` — 初始化关闭状态接口
- `16ecb4a6780484bfaecda9a8cae9fd80dfd5b813` — 本轮 CI 全绿的代码基准

本阶段所有改动均推送到 `fix/windows-admin-bootstrap`，未直接改写 `main`。

## 三、测试真实结果

CI run #47050766957：

| 检查项 | 真实结果 |
|---|---|
| 前端依赖安装、测试与生产构建 | PASS |
| 后端自动化测试 | **17 passed，1 warning** |
| 数据库迁移升级 | PASS |
| P0 降级至 0002 后原用户记录保留 | PASS |
| 重新升级后旧用户安全默认角色与启用状态 | PASS |
| 完整测试库 downgrade base / clean upgrade | PASS |
| 浏览器首次管理员初始化流程 | PASS |
| 普通用户初始化入口关闭与直达后台拦截 | PASS |
| Windows EXE 打包 | PASS |
| Windows EXE 干净环境首次启动与健康检查 | PASS |
| EXE 浏览器注册、首次管理员领取 | PASS |
| 首次领取后凭证删除 | PASS |
| EXE 第二次启动不重新生成初始化凭证 | PASS |

CI 总结果：**success**。

## 四、浏览器验收截图

浏览器证据 ZIP：[下载 pawverse-browser-evidence](https://github.com/xiaozhaotext/-PawVerse/actions/runs/47050766957/artifacts/15692911341)

包含：
- `00-admin-bootstrap.png` — 首次管理员初始化界面
- `01-pet-profile.png` — 宠物身份档案
- `02-home-desktop.png` — 3D 家园
- `03-wardrobe.png` — 穿搭
- `04-memories-mobile.png` — 移动端回忆页
- `05-community-challenge.png` — 现有挑战闭环回归
- `acceptance.json` — 浏览器验收流程记录

EXE 干净环境构建产物及启动截图：[下载 PawVerse-Windows-x64](https://github.com/xiaozhaotext/-PawVerse/actions/runs/47050766957/artifacts/15692753799)

EXE 截图：`exe-admin-bootstrap.png`。

## 五、迁移与回滚结果

- `0003` 增加 `role`、`is_active` 和单一最高管理员唯一索引。
- `0004` 增加密码找回凭证表。
- CI 将测试数据库降级到 `0002`，确认原有 users 记录仍在；重新升级到 head 后，原有账号按 `role=user`、`is_active=true` 的安全默认值恢复。
- 随后在隔离测试数据库执行完整 `downgrade base` 和重新 `upgrade head`，结果通过。
- 注意：完整降级到 `base` 会删除业务表，只用于隔离测试库；生产环境回滚应按版本迁移策略操作，不可对生产数据执行全量 base downgrade。

## 六、未做清单与边界

1. 邮件服务未配置，因此忘记密码目前是 Windows 本机文件找回，不支持向邮箱发送重置链接。
2. 尚未在 Muse 的个人 Windows 电脑上手工复测；当前 EXE 首启、管理员领取和二次启动验证来自 GitHub Windows runner 的干净环境。
3. P1 通用事件引擎尚未开始；没有提前开发 P2–P6。
4. 本次没有删除或重构已有宠物、作品、回忆和挑战功能。

## 七、下一阶段门禁

P0 代码与 GitHub Windows CI 已通过，现提交 Muse 克隆复核。**在 Muse 明确验收 P0 前，不启动 P1。**
