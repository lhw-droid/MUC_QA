# 功能与改进详情（FEAT）

> 状态以 [00-inbox.md](00-inbox.md) 为准；本文件写背景、范围、验收和依赖。

## 模板

```md
## FEAT-xxx 标题

- 类型：功能 / 改进
- 状态：待确认
- 优先级：P2
- 关联：REQ-xxx、Q-xxx

- 背景 / 现状：
- 目标：
- 范围：
- 非目标：
- 验收标准：
  - [ ] ...
- 风险 / 待确认：
- 涉及文件 / 接口：
```

---

<a id="feat-001" name="feat-001"></a>

## FEAT-001 登录支持用户名或邮箱

- 类型：功能
- 状态：待确认
- 优先级：P2
- 关联：REQ-001

- 背景 / 现状：后端 `LoginRequest` 已支持 `identifier` / `username` / `email` 三选一；前端登录只提交 `username`，页面上也没有说明可以输邮箱。
- 目标：登录表单允许输入用户名或邮箱，统一走 `POST /api/v1/auth/login`。
- 范围：前端登录表单的标签、placeholder、提交字段和错误提示；后端不需要改。
- 非目标：不新增手机号登录，不改注册流程。
- 验收标准：
  - [ ] 用户名 + 密码可以登录
  - [ ] 邮箱 + 密码可以登录
  - [ ] 错误凭据返回 401，并显示后端 `error.message`
  - [ ] 移动端输入框类型和键盘合适
- 风险 / 待确认：邮箱大小写是否统一转小写（后端已 `lower` 处理）；是否需要“用户名/邮箱”二选一的显式提示。
- 涉及文件 / 接口：`frontend/app.js`（登录提交）、`backend/app/schemas/auth.py`、`POST /auth/login`。

---

<a id="feat-002" name="feat-002"></a>

## FEAT-002 浏览量按设备 + 时间窗去重

- 类型：功能
- 状态：已完成
- 优先级：P1
- 关联：REQ-002、REQ-008

- 背景 / 现状：`GET /questions/{id}` 每次调用都会让 `views_count + 1`，刷新几次就能刷高。
- 目标：同一设备在时间窗内只计一次，减少刷新和误触造成的虚高。
- 范围：`question_service.get_detail` / `questions_repo.increment_views`；新增访问记录表或缓存键。
- 非目标：不做登录用户去重、不做第三方统计。
- 验收标准：
  - [x] 同一设备 8 小时内重复打开同一问题只 +1
  - [x] 换设备，或超过时间窗再打开 +1
  - [x] 匿名用户也可用
  - [x] 不破坏 `is_liked` / `is_favorited` 等字段
  - [x] 详情接口延迟不明显增加（见 REQ-008）
- 风险 / 待确认：采用浏览器 localStorage 保存设备标识，按同一问题、同一标识的 8 小时时间窗计数。清除站点数据、使用隐私窗口或更换浏览器会产生新标识；未使用 IP 去重。详情接口延迟未明显增加。
- 涉及文件 / 接口：`backend/app/services/question_service.py`、`backend/app/repositories/questions.py`、`backend/app/db/migrations.py`。

---

<a id="feat-003" name="feat-003"></a>

## FEAT-003 “我的”页面分类高亮

- 类型：改进
- 状态：待确认
- 优先级：P3
- 关联：REQ-014、REQ-012

- 背景 / 现状：“我的”页面中虽然列出本人问题，但没有当前分类的视觉状态。
- 目标：当前所处页面的标签高亮，
- 范围：`frontend/app.js` 的 `renderMine`；
- 非目标
- 验收标准：
  - [ ] 点击“我的提问”后，显示当前用户的所有提问，“我的提问”背景颜色更改
  - [ ] “我的回答”同上
- 风险 / 待确认：现在“我的”页没有分类控件，需要确认是新增筛选栏还是在问题卡片上做分类标签高亮。
- 涉及文件 / 接口：`frontend/app.js`、`GET /users/{id}/questions`。

---

<a id="feat-004" name="feat-004"></a>

## FEAT-004 气泡提醒改为悬浮提示

- 类型：改进
- 状态：待确认
- 优先级：P3
- 关联：REQ-018

- 背景 / 现状：`#notice` 是页面中的一行文字，滚动后可能看不到，成功/失败提示不够明显，且不美观。
- 目标：用固定或悬浮气泡显示操作结果，自动消失，不遮挡主要操作。
- 范围：`frontend/app.js` 的 `notify`、`frontend/style.css` 的提示样式。
- 非目标：
- 验收标准：
  - [ ] 成功和失败都显示气泡
  - [ ] 3–5 秒后自动消失
  - [ ] 不阻挡按钮点击，移动端不遮挡底部导航
  - [ ] 使用 `role="status"` 或 `aria-live`，屏幕阅读器可感知
- 风险 / 待确认：是否需要区分 info / success / error 三种颜色；连续操作时是否合并提示。
- 涉及文件 / 接口：`frontend/app.js`、`frontend/style.css`。

---

<a id="feat-005" name="feat-005"></a>

## FEAT-005 收藏页默认展示全部收藏

- 类型：改进
- 状态：待确认
- 优先级：P3
- 关联：REQ-014

- 背景 / 现状：收藏页默认 `state.favoriteType = 'question'`，只看问题；后端 `/me/favorites` 已支持 `target_type=all`。
- 目标：进入收藏页默认展示全部，用户仍可切换到“只看问题/回答”。
- 范围：`frontend/app.js` 的 `renderSaved` 默认值和下拉框选项。
- 非目标：不改后端收藏接口。
- 验收标准：
  - [ ] 首次进入收藏页显示全部收藏
  - [ ] 切换到问题/回答后列表正确
  - [ ] 切换时重置到第 1 页
  - [ ] 空状态文案区分“没有收藏”和“该类型没有收藏”
- 风险 / 待确认：无。
- 涉及文件 / 接口：`frontend/app.js`、`GET /me/favorites?target_type=all`。

---

<a id="feat-006" name="feat-006"></a>

## FEAT-006 采纳回答置顶

- 类型：改进
- 状态：待确认
- 优先级：P2
- 关联：REQ-005、REQ-017、BUG-004

- 背景 / 现状：BUG-004 已提供回答排序控件；后端 `hottest` 会把采纳回答置顶，但 `oldest` / `newest` 不会，默认排序仍是 `oldest`，所以采纳回答不一定在第一页第一条。
- 目标：问题详情中已采纳回答固定在第一页第一条，不受当前排序方式影响。
- 范围：后端 `SORT_EXPRESSIONS` 给三种排序都加上 `a.is_accepted DESC`，或新增独立的 accepted 优先排序；前端排序控件保持不变。
- 非目标：不改采纳/取消采纳的权限规则。
- 验收标准：
  - [ ] `oldest` / `newest` / `hottest` 三种排序下，采纳回答都在第一页第一条
  - [ ] 取消采纳后恢复原排序
  - [ ] 分页、总数和 `accepted_answer_id` 不受影响
  - [ ] 其他排序方式（oldest/newest）仍可选择
- 风险 / 待确认：如果产品希望“默认 oldest，只把采纳置顶”，需要在后端单独加排序，而不是直接复用 `hottest`（后者还会按点赞排序）。
- 涉及文件 / 接口：`frontend/app.js`、`backend/app/repositories/answers.py`。

---

<a id="feat-007" name="feat-007"></a>

## FEAT-007 公开站点共享数据库 / 多人共用

- 类型：功能
- 状态：待验证
- 优先级：P2
- 关联：FEAT-009、FEAT-010、Q-001

- 背景 / 现状：没有后端时页面进入个人演示模式，数据存在 `localStorage['muc_qa_demo']`；每位访问者数据隔离，其他同学看不到。
- 目标：让同一局域网或公网上的多个设备看到同一份问题/回答数据。
- 范围：部署后端 + 共享数据库；前端走 live 模式；处理 CORS、HTTPS、备份和数据隔离。
- 非目标：不做多租户、不做分布式部署。
- 验收标准：
  - [ ] 设备 A 发布问题，设备 B 刷新后能看到
  - [ ] 设备 B 回答后，A 能看到并采纳
  - [ ] 刷新、重启服务后数据仍在
  - [ ] 未登录可浏览，发布需登录
- 风险 / 待确认：公开站点的定位（演示还是共享）需要先由 Q-001 决定；共享后需要处理垃圾内容和备份。
- 涉及文件 / 接口：部署配置、`backend/.env`、`frontend/app.js` 的 API 地址、数据库备份。

---

<a id="feat-008" name="feat-008"></a>

## FEAT-008 回答来源 / 适用范围 / 信息时间字段

- 类型：功能
- 状态：不修复
- 优先级：P2
- 关联：REQ-016、Q-001

- 背景 / 现状：原型和旧前端曾提供来源字段，但当前 `backend/app/schemas/answer.py` 的 `AnswerCreateRequest` 只有 `content`；`backend/app/db/migrations.py` 也没有来源字段。原型和旧前端有 `source_name`、`source_url`、`applicable_scope`、`information_updated_at`，当前 v2 前端已移除。
- 目标：先确认是否要在 v2 恢复这四个可选字段；确认后在后端、数据库、接口、前端表单和详情展示中同步实现。
- 范围：`answers` 表迁移、`AnswerCreateRequest` / `AnswerUpdateRequest` / `AnswerDetail`、仓储读写、前端回答表单和展示。
- 非目标：不强制每条回答都填来源；不做来源可信度评分。
- 验收标准：
  - [ ] 发布回答时可填来源名称、来源链接、适用范围、信息日期（均可选）
  - [ ] URL 和日期格式有校验
  - [ ] 详情页展示来源信息，链接使用 `http/https` 且 `rel="noopener noreferrer"`
  - [ ] 旧回答不受影响
  - [ ] 不把演示数据伪装成学校官方答复
- 风险 / 待确认：当前 v1 后端没有这些字段，属于“原型/旧前端有、当前 v1 没有”的偏差；需要先决定以哪版为准。
- 涉及文件 / 接口：`backend/app/schemas/answer.py`、`backend/app/db/migrations.py`、`backend/app/repositories/answers.py`、`frontend/app.js`。

---

<a id="feat-009" name="feat-009"></a>

## FEAT-009 PostgreSQL / MySQL 支持与迁移

- 类型：功能
- 状态：搁置
- 优先级：P2
- 关联：Q-002、REQ-006

- 背景 / 现状：默认 SQLite；`backend/app/db/dialects.py` 有 PostgreSQL 方言适配，`PostgresDatabase` 也已实现，但没有真实 PostgreSQL 验收；MySQL 没有适配。
- 目标：确定生产数据库并完成迁移、验证和备份方案。
- 范围：数据库选型、建库、连接串、迁移、连接池、备份恢复、测试。
- 非目标：不做多数据库同时运行。
- 验收标准：
  - [ ] `/api/v1/health` 显示实际后端（sqlite / postgres）
  - [ ] 迁移在空库上一次成功，重复执行安全
  - [ ] 注册、登录、问题、回答、点赞、收藏、搜索、分页全部通过
  - [ ] 旧 SQLite 数据有迁移或明确不迁移的结论
  - [ ] 备份和恢复演练成功
- 风险 / 待确认：选 PostgreSQL 还是 MySQL；是否保留 SQLite 作为测试模式；连接池和并发写入。
- 涉及文件 / 接口：`backend/app/db/database.py`、`backend/app/db/dialects.py`、`backend/app/db/migrations.py`、`backend/.env`。

---

<a id="feat-010" name="feat-010"></a>

## FEAT-010 Nginx / HTTPS / 服务端日志

- 类型：功能
- 状态：搁置
- 优先级：P3
- 关联：FEAT-007、FEAT-009

- 背景 / 现状：目前只有本地 `uvicorn` 和 `http.server`，没有反向代理、TLS 和正式日志。
- 目标：用 Nginx 或 Caddy 统一入口，提供 HTTPS、静态前端、API 反向代理和访问/错误日志。
- 范围：域名/证书、反向代理、静态目录、日志轮转、上传大小和超时。
- 非目标：不做 CDN、不做 WAF。
- 验收标准：
  - [ ] HTTPS 可访问，HTTP 自动跳转 HTTPS
  - [ ] `/api/*` 反代到后端，其余走静态前端
  - [ ] 访问日志和错误日志落盘并按天/大小轮转
  - [ ] 前端同源访问，不再依赖 CORS
  - [ ] 大请求体、超时和 502 有明确提示
- 风险 / 待确认：是否有域名和证书；校园网是否允许 80/443 入站。
- 涉及文件 / 接口：部署配置、`frontend/` 静态目录、后端端口。

---

<a id="feat-011" name="feat-011"></a>

## FEAT-011 真实校园问答知识库

- 类型：功能
- 状态：待确认
- 优先级：P3
- 关联：FEAT-008

- 背景 / 现状：当前预置问题只是演示提问，不包含编造的官方答案；没有经过核验的知识条目。
- 目标：建立一批可核验的校园问答条目，标注来源、适用范围和更新时间。
- 范围：选题、官方来源核对、录入、审核、过期标记、免责声明；可先做 20–50 条。
- 非目标：不替代学校官方通知，不做自动抓取。
- 验收标准：
  - [ ] 每条有来源名称/链接、适用范围、信息日期
  - [ ] 内容与学校最新官方通知一致
  - [ ] 过期或变更时有标记/更新记录
  - [ ] 页面明确提示“以学校最新通知为准”
- 风险 / 待确认：谁负责核对；来源链接失效如何处理；是否需要审核角色。
- 涉及文件 / 接口：`backend/scripts/seed_demo.py`、`backend/app/db/seeds.py`、前台展示。

---

<a id="feat-012" name="feat-012"></a>

## FEAT-012 修改内容功能存在不足

- 类型：改进
- 状态：待确认
- 优先级：P2
- 关联：REQ-015

- 背景 / 现状：当前编辑问题只用 `prompt` 改标题和正文，编辑回答只改正文；分类、标签不能在页面上修改，取消和校验体验较弱。
- 目标：点击问题的编辑按钮后，跳转至提问界面，各字段填充现有内容；点击回答的编辑按钮后，原本展示回答的地方变为输入框，自动填充原有内容。保存后详情和列表同步更新，在用户重新发布之前数据库中的内容不应被修改。
- 范围：`frontend/app.js` 的 `renderQuestion`、`editQuestion`、`editAnswer`；后端 `PATCH /questions/{id}` 和 `PATCH /answers/{id}` 已支持部分字段，确认后补齐。
- 非目标：不做富文本编辑器，不做历史版本，不做多人同时编辑冲突处理。
- 验收标准：
  - [ ] 作者或管理员在问题/回答详情能看到“编辑”入口
  - [ ] 问题可修改标题、正文、分类、标签
  - [ ] 回答可修改正文
  - [ ] 取消不保存；校验错误有明确提示
  - [ ] 保存后详情、列表、回答数等展示一致
  - [ ] 非作者、非管理员看不到入口，直接调接口返回 403
- 风险 / 待确认：如果时间不够，可以先只做标题/正文，但要在文档里写清“分类/标签暂不支持页面修改”。
- 涉及文件 / 接口：`frontend/app.js`、`PATCH /questions/{id}`、`PATCH /answers/{id}`。
