# 数据库设计
迁移 `0001` 建立 17 张业务表；`alembic_version` 为迁移控制表。模型定义与首次迁移快照分离，后续修改必须新建迁移，不能编辑已发布的 0001。

```mermaid
erDiagram
 users ||--o{ user_sessions : authenticates
 users ||--o{ pets : owns
 users ||--o{ notifications : receives
 users ||--o{ audit_logs : acts
 pets ||--o{ pet_photos : stores
 pets ||--o{ pet_appearance_profiles : describes
 pets ||--o{ pet_models : owns
 pet_models ||--o{ pet_model_versions : versions
 pets ||--o{ pet_3d_jobs : requests
 pet_models o|--o{ pet_3d_jobs : produces
```

```mermaid
erDiagram
 pets ||--o{ pet_outfit_records : wears
 pet_outfits ||--o{ pet_outfit_records : selected
 pets ||--o{ pet_interaction_records : interacts
 pets ||--o{ pet_growth_events : grows
 pets ||--o{ pet_memories : remembers
 pets ||--o{ works : creates
 works ||--o{ work_media : contains
```

| 表 | 关键字段与约束 |
|---|---|
| users | UUID，email 唯一规范小写，scrypt 密码哈希 |
| user_sessions | user_id FK；随机令牌只存 SHA256；7 天过期 |
| pets | UUID 即 Pet ID；user_id；猫/狗、名称、毛色、性格、生日 |
| pet_photos | pet_id；私有对象键，不接受用户路径 |
| pet_appearance_profiles | pet_id；description；source=manual，不能伪造 AI 结果 |
| pet_models | pet_id；逻辑模型名称 |
| pet_model_versions | model_id；(model_id, version) 唯一；source、文件键 |
| pet_3d_jobs | pet_id、model_id、status、attempts、error |
| pet_outfits | 共享配饰目录，系统预置 3 色蝴蝶结 |
| pet_outfit_records | pet_id、outfit_id；追加历史，最新一条为当前穿戴 |
| pet_interaction_records | pet_id；pet/play/feed/rest |
| pet_growth_events | pet_id；标题、内容、创建时间 |
| pet_memories | pet_id；标题、内容、创建时间 |
| works | pet_id；标题 |
| work_media | work_id；私有图片对象键 |
| notifications | user_id；模型完成通知 |
| audit_logs | user_id；动作；不记录密码、令牌、原始图片 |

所有表含 UUID 与 UTC created_at。宠物删除依赖数据库 CASCADE，文件由服务清理；任务 model_id 使用 SET NULL；共享 outfit 使用 RESTRICT。用户无注销接口，本期仅退出登录，避免误删。

备份：停止服务后 `python scripts/backup.py`，同时保存数据库和上传文件。恢复：停止服务，另存现有 storage，解压备份中的 storage 到项目根，启动执行迁移。SQLite backup API 确保数据库快照一致，停止服务确保媒体与数据库一致。

PostgreSQL 预留：设置 DATABASE_URL 并安装 psycopg 驱动；当前验收只覆盖 SQLite，不宣称 PostgreSQL/S3 已验证。
