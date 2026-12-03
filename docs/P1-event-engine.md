# P1 通用事件引擎与穿搭挑战闭环

## 交付范围
1. 活动模板：后台创建、查看模板；默认 14 天 SOP 分段为预热报名、作品征集、投票扩散、颁奖入库复盘。
2. 活动管理：从模板创建草稿、发布、逐阶段推进；后台展示当前状态、阶段和迁移历史。
3. 状态机：仅允许 draft → signup_open → ongoing → voting → ended → results_published；跳级、回退、重复推进均返回 409。老挑战通过 legacy_challenge_id 关联事件，兼容字段 Challenge.status 同步维护。
4. 公开分享：/challenges、/challenges/{id} 与 /share/challenges/{id} 无登录可浏览作品与榜单；作品图片仅对已公开参赛作品开放。榜单每 5 秒刷新，排序只按有效投票数。
5. 好友助力：独立 assist API，只累加 exposure，不触碰 ChallengeVote；设备按挑战/作品唯一，设备 20 次/日、账号 30 次/日限流。投票继续保留每账号每活动一票、禁止自投，并新增设备每活动一票的数据库唯一约束。
6. 归因：带水印分享链接打开时记录 visit，投稿和投票记录 submit/vote；幂等键防止刷新重复计数。
7. 结果沉淀：结果发布时给所有参赛作品建立完赛成长事件与活动标签；获奖作品建立 EventAward，获奖宠物收到通知并在宠物荣誉页可查。重复发布按唯一键/查询幂等。
8. BUG-P1-02：公布前重颁时原通知与成长记录原地更新；公布后状态机不允许再改结果。

## 数据迁移
- 0005：通用模板、事件、阶段、水印、归因五表。
- 0006：增加 legacy_challenge_id 与报名/投票时间窗；新增事件迁移历史、好友助力、荣誉记录、作品活动标签四表；投票增加设备摘要字段。
- 迁移会创建“首场穿搭挑战模板”，并将升级前全部 challenges 行复制为关联 Event 和四段 EventStage；原 challenges、entries、votes 不删除、不重建，旧 ID 和关系保留。
- 旧活动状态映射：draft→draft、active→ongoing、closed→ended、results_published→results_published。旧记录无效时间会回退为创建时间起 14 天窗口，不跳过数据。
- 已有通用活动状态 published 规范化为 signup_open，并写迁移历史。

## API 核心
- GET/POST /api/admin/event-templates
- GET /api/admin/events
- POST /api/admin/events、POST /api/admin/events/{id}/publish
- POST /api/admin/events/{id}/transition
- GET /api/events、GET /api/events/{id}
- POST /api/admin/events/{id}/watermarks
- POST /api/events/w/{code}/track
- GET /api/admin/events/{id}/attribution
- GET /api/challenges、GET /api/challenges/{id}（公开）
- POST /api/challenges/{id}/entries、/votes、/entries/{entry_id}/assist
- GET /api/pets/{pet_id}/honors

## 验收边界
外部社交平台像素、第三方渠道 webhook、图片级可见水印渲染未接入；当前水印为可分享短码链接及站内访问/投稿/投票归因。设备 ID 由前端持久化并传入，不能替代生产级反作弊风控；服务端同时保留账号唯一约束和每日速率限制。Windows 端完整浏览器实测与实际存量数据库演练仍需以 CI 和 Muse 本地验收记录为准。
