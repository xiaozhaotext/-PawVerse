# P1 通用事件引擎

## 本期范围
- 活动模板：管理员维护可复用模板，默认提供 14 天四段 SOP。
- 活动实例：从模板生成活动及阶段时间窗，草稿发布后对登录用户可见。
- SOP 分段：预热报名（D1–D3）、作品征集（D4–D7）、投票扩散（D8–D11）、颁奖入库复盘（D12–D14）；阶段状态按 UTC 时间动态计算为 pending / active / completed。
- 水印回流：为活动推广人生成独立短码，访问/报名/投稿/投票/分享事件按幂等键归因，后台可按推广码查看分动作计数。只保存动作与不可逆幂等摘要，不采集姓名、手机号等个人信息。
- BUG-P1-02：荣誉在结果公布前属于可变的待发布决定。改颁标签时，原通知与成长事件在原记录上更新，不追加新记录；公布后仍锁定，不能再修改。这样宠物时间线只呈现最终荣誉，不留下已撤销的旧标签。

## API
- GET/POST `/api/admin/event-templates`
- POST `/api/admin/events`、POST `/api/admin/events/{id}/publish`
- GET `/api/events`、GET `/api/events/{id}`
- POST `/api/admin/events/{id}/watermarks`
- POST `/api/events/w/{code}/track`
- GET `/api/admin/events/{id}/attribution`

## 数据与验收边界
迁移 0005 新增模板、活动、阶段、水印和归因五张表；所有数据外键约束，归因 `(watermark_id, idempotency_key)` 唯一。14 天模板按 0–3、3–7、7–11、11–14 天切分，时间区间左闭右开。当前只实现 API/持久化/自动阶段计算与归因统计，不把外部社交平台点击、真实转化或第三方水印图片渲染声称为已接通；真实渠道接入另行验收。
