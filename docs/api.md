# API 约定
运行后 `/docs` 提供交互 OpenAPI，`/openapi.json` 提供完整机器文档。业务响应为 JSON；失败使用标准 `{detail: ...}`；校验错误为 422。文件上传使用 multipart。

| 模块 | 路径 | 行为 |
|---|---|---|
| 认证 | POST /api/auth/register、login、logout；GET /api/auth/me | HttpOnly 同站 Cookie，会话落库 |
| 宠物 | GET/POST /api/pets；GET/PUT/DELETE /api/pets/{id} | 创建、查询、编辑、级联删除 |
| 照片 | GET/POST /api/pets/{id}/photos | 校验解码、缩放、去 EXIF、私有存储 |
| 外观 | GET/POST /api/pets/{id}/appearance | 人工外观记录 |
| 识别 | POST /api/pets/{id}/recognize | 未接入时 503 |
| 模型 | GET/POST /api/pets/{id}/models | GLB 导入；可带 model_id 追加版本 |
| 任务 | GET/POST /api/pets/{id}/jobs | 默认 preset；云生成返回 503 |
| 衣橱 | GET /api/outfits；GET /api/pets/{id}/outfits；POST /api/pets/{id}/outfits/{outfit_id} | 目录、当前配饰、穿戴历史 |
| 互动 | POST /api/pets/{id}/interactions | action: pet/play/feed/rest |
| 回忆/成长 | GET/POST /api/pets/{id}/notes/{memories或growth}；DELETE 同路径/{note_id} | 记录与删除 |
| 作品 | GET/POST /api/pets/{id}/works；DELETE 同路径/{work_id} | title + file，私有作品 |
| 媒体 | GET /api/media/{photos或models或works}/{item_id} | 逐请求校验归属，私有缓存策略 |
| 通知 | GET /api/notifications | 最近 30 条当前用户消息 |
| 健康 | GET /api/health | 本地服务及未接入能力状态 |

本版本为本地开发底座：Cookie 在 localhost 使用 HTTP。正式公网部署前需 HTTPS/secure cookie、登录限流、密码找回、上传配额、任务并发控制与服务端监控；当前只允许一个 uvicorn worker。

| 活动 | GET /api/challenges；GET /api/challenges/{id} | 已发布活动列表、参赛作品、真实票数与个人参与状态 |
| 报名 | POST /api/challenges/{id}/entries | 每位用户每场限一份；作品和宠物必须归属当前账号 |
| 投票 | POST /api/challenges/{id}/votes | 每位用户每场限一票；禁止自投；只在活动时间窗内开放 |
| 活动管理 | GET/POST /api/admin/challenges；POST /api/admin/challenges/{id}/status?status=active\|closed | 管理员创建草稿、发布和结束活动 |
| 荣誉结果 | POST /api/admin/challenges/{id}/awards；POST /api/admin/challenges/{id}/publish-results | 结束后设置作品荣誉并发布结果 |
