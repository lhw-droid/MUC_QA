# MUC_QA 后端接口文档（API v1）

面向前端同学的接口说明。启动服务后，交互式文档在 `/docs`，本文件是纯文本版清单。
文中所有示例响应都是从真实服务中导出的实际数据。

---

## 0. 快速上手（5 分钟跑通）

### 0.1 三种查看方式

| 方式 | 地址 | 适合场景 |
| --- | --- | --- |
| Swagger 调试台 | `http://127.0.0.1:8000/docs` | 想直接点按钮发请求；点右上角 **Authorize** 填入令牌后即可调用需要登录的接口 |
| ReDoc | `http://127.0.0.1:8000/redoc` | 只读、排版更适合通读 |
| OpenAPI 描述 | `http://127.0.0.1:8000/openapi.json` | 生成前端 TS 类型、导入 Postman / Apifox |

### 0.2 一次完整调用链

下面按「注册 → 发问题 → 回答 → 采纳」的顺序走一遍，每一步都标注了参数和返回。

> 这些示例是 **cmd.exe** 写法（续行符 `^`、JSON 内层引号写成 `\"`）。
> 用 PowerShell 的话，续行符换成反引号，JSON 用单引号包起来即可，见 0.3。

**① 健康检查（不需要登录）**

```bash
curl.exe http://127.0.0.1:8000/api/v1/health
```

```json
{ "status": "ok", "app": "MUC_QA", "version": "1.0.0", "database": "sqlite", "location": ".../data/muc_qa.db" }
```

**② 注册（直接返回令牌，不用再登录）**

```bash
curl.exe -X POST http://127.0.0.1:8000/api/v1/auth/register ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"li_test\",\"email\":\"li_test@example.com\",\"password\":\"Test12345\"}"
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `username` | 是 | 3-20 位字母 / 数字 / 下划线，不区分大小写唯一 |
| `email` | 是 | 邮箱，不区分大小写唯一 |
| `password` | 是 | 至少 8 位，且同时包含字母和数字 |
| `nickname` | 否 | 昵称，缺省等于用户名 |

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "Bearer",
  "expires_in": 604800,
  "user": { "id": 1, "username": "li_test", "nickname": "li_test", "role": "student" }
}
```

**③ 发布问题（需要登录）**

```bash
curl.exe -X POST http://127.0.0.1:8000/api/v1/questions ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer <access_token>" ^
  -d "{\"title\":\"选修课怎么选\",\"content\":\"想听听大家的经验。\",\"category_slug\":\"course-selection\",\"tags\":[\"选课\"]}"
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `title` | 是 | 4-100 字 |
| `content` | 是 | 5-5000 字 |
| `category_slug` 或 `category_id` | 二选一 | 分类，可取 `GET /categories` 的返回值 |
| `tags` | 否 | 最多 5 个，每个不超过 20 字 |

返回问题详情对象（含 `id`、`author`、`category`、`tags`、各计数与时间）。

**④ 查询列表（不需要登录）**

```bash
curl.exe "http://127.0.0.1:8000/api/v1/questions?category=course-selection&sort=newest&page=1&page_size=20"
```

返回统一分页结构，见 1.2。

**⑤ 回答（需要登录）**

```bash
curl.exe -X POST http://127.0.0.1:8000/api/v1/questions/1/answers ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer <access_token>" ^
  -d "{\"content\":\"建议先看课程评价再决定。\"}"
```

**⑥ 采纳回答（仅提问者本人）**

```bash
curl.exe -X POST http://127.0.0.1:8000/api/v1/questions/1/accept ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer <access_token>" ^
  -d "{\"answer_id\": 1}"
```

采纳成功后问题 `is_solved` 自动变为 `true`，被采纳回答的 `is_accepted` 为 `true`。

**⑦ 点赞 / 收藏（幂等，重复调用不重复计数）**

```bash
curl.exe -X PUT http://127.0.0.1:8000/api/v1/questions/1/like -H "Authorization: Bearer <access_token>"
curl.exe -X PUT http://127.0.0.1:8000/api/v1/questions/1/favorite -H "Authorization: Bearer <access_token>"
```

```json
{ "liked": true, "likes_count": 3 }
```

### 0.3 PowerShell 写法

Windows PowerShell 里 `curl` 是 `Invoke-WebRequest` 的别名，参数不兼容，请写 `curl.exe`，
并注意续行用反引号、JSON 用单引号（单引号内不做任何转义）：

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/auth/register `
  -H "Content-Type: application/json" `
  -d '{"username":"li_test","email":"li_test@example.com","password":"Test12345"}'
```

也可以改用 `Invoke-RestMethod`：

```powershell
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/questions" `
  -ContentType "application/json" -Headers $headers `
  -Body (@{ title = "选修课怎么选"; content = "想听听大家的经验。"; category_slug = "course-selection" } | ConvertTo-Json)
```

### 0.4 返回格式总览

| 情况 | HTTP | 返回体 |
| --- | --- | --- |
| 查询单条 / 创建 / 修改 | 200 / 201 | 资源对象（字段见各接口说明） |
| 列表查询 | 200 | `{ items, total, page, page_size, pages, has_prev, has_next }` |
| 删除问题 / 删除回答 | 204 | 无（空响应体） |
| 点赞 / 收藏 / 已解决 / 采纳 | 200 | 状态对象，例如 `{ "liked": true, "likes_count": 3 }` |
| 任何失败 | 4xx / 5xx | `{ "error": { "code", "message", "details" } }`，见 1.1 |

> 所有时间都是 UTC ISO-8601 字符串；所有计数都是整数；`is_solved` / `is_accepted` / `liked` /
> `favorited` 是布尔值。

---

## 1. 通用约定

| 项目 | 约定 |
| --- | --- |
| 基础地址 | `http://127.0.0.1:8000` |
| 接口前缀 | `/api/v1`（下文中路径均省略该前缀） |
| 请求体 | `Content-Type: application/json`，UTF-8 |
| 认证方式 | `Authorization: Bearer <access_token>` |
| 时间格式 | UTC ISO-8601，例如 `2026-10-14T17:23:30.101360Z` |
| 分页结构 | 见下 |

### 1.1 错误格式（所有接口统一）

```json
{
  "error": {
    "code": "validation_error",
    "message": "请求参数校验失败",
    "details": [
      { "field": "page", "message": "Input should be greater than or equal to 1" }
    ]
  }
}
```

`details` 在多数错误中为 `null`；参数校验失败时是字段级错误列表，前端可据此在表单上高亮。

| HTTP | code | 常见原因 |
| --- | --- | --- |
| 400 | `bad_request` | 请求本身不合法 |
| 400 | `invalid_password` | 修改密码时当前密码不正确 |
| 400 | `answer_question_mismatch` | 采纳的回答不属于该问题 |
| 400 | `no_accepted_answer` | 取消采纳时该问题还没有采纳任何回答 |
| 401 | `unauthorized` | 未登录、令牌无效或已过期（响应头带 `WWW-Authenticate: Bearer`） |
| 403 | `forbidden` | 已登录但无权限（不是作者 / 不是管理员 / 账号被停用） |
| 404 | `not_found` | 问题、回答或用户不存在 |
| 409 | `conflict` | 用户名或邮箱已被注册 |
| 422 | `validation_error` | 参数或请求体校验失败 |
| 500 | `internal_error` | 服务端异常（详情见服务端日志） |

### 1.2 分页结构

所有列表接口统一返回：

```json
{
  "items": [],
  "total": 137,
  "page": 1,
  "page_size": 20,
  "pages": 7,
  "has_prev": false,
  "has_next": true
}
```

* `page` 从 1 开始；`page_size` 默认 20，上限 100（可用环境变量调整），超限返回 422
* `pages` 为总页数，`has_prev` / `has_next` 供前端直接控制翻页按钮

## 2. 枚举值

### 2.1 分类（启动时自动写入，可用 `GET /categories` 获取）

| slug | 名称 | 说明 |
| --- | --- | --- |
| `course-study` | 课程学习 | 专业课程学习与作业答疑 |
| `course-selection` | 选课经验 | 选课建议与课程评价 |
| `exam-prep` | 考试复习 | 考试复习与备考经验 |
| `campus-life` | 校园生活 | 宿舍、食堂与校园设施 |
| `admin-process` | 办事流程 | 证明开具、申请办理等流程 |
| `career` | 实习就业 | 实习、就业与升学经验 |
| `clubs` | 社团活动 | 社团招新与校园活动 |
| `resources` | 资源分享 | 学习资料与校园资源分享 |
| `others` | 其他 | 其它问题与经验分享 |

### 2.2 其它枚举

| 参数 | 取值 | 说明 |
| --- | --- | --- |
| 问题 `sort` | `newest`（默认）/ `oldest` / `updated` / `hottest` / `most_answers` / `most_views` / `most_likes` | 非法值返回 422 |
| 回答 `sort` | `oldest`（默认）/ `newest` / `hottest` | 非法值返回 422 |
| 搜索 `type` | `all`（默认）/ `question` / `answer` | 只搜某一类 |
| 收藏 `target_type` | `question` / `answer` / `all`（默认） | 我的收藏筛选 |
| 用户 `role` | `student` / `admin` | 管理员可修改 / 删除任何内容 |

## 3. 接口速查表

“登录”列 ✅ 表示必须带 `Authorization` 头。

| 方法 | 路径 | 登录 | 说明 |
| --- | --- | --- | --- |
| POST | `/auth/register` | | 注册（直接返回令牌） |
| POST | `/auth/login` | | 登录 |
| GET | `/auth/me` | ✅ | 当前用户资料 + 统计 |
| PATCH | `/auth/me` | ✅ | 修改昵称 / 简介 / 头像 |
| PUT | `/auth/password` | ✅ | 修改密码 |
| GET | `/questions` | | 问题列表（筛选 / 排序 / 分页） |
| POST | `/questions` | ✅ | 发布问题 |
| GET | `/questions/{id}` | | 问题详情（浏览量 +1） |
| PATCH | `/questions/{id}` | ✅ | 修改问题 |
| DELETE | `/questions/{id}` | ✅ | 删除问题 |
| PUT / DELETE | `/questions/{id}/like` | ✅ | 点赞 / 取消点赞 |
| PUT / DELETE | `/questions/{id}/favorite` | ✅ | 收藏 / 取消收藏 |
| POST / DELETE | `/questions/{id}/solve` | ✅ | 标记已解决 / 取消 |
| POST / DELETE | `/questions/{id}/accept` | ✅ | 采纳回答 / 取消采纳 |
| GET | `/questions/{id}/answers` | | 该问题下的回答列表 |
| POST | `/questions/{id}/answers` | ✅ | 发布回答 |
| GET | `/answers/{id}` | | 回答详情 |
| PATCH | `/answers/{id}` | ✅ | 修改回答 |
| DELETE | `/answers/{id}` | ✅ | 删除回答 |
| PUT / DELETE | `/answers/{id}/like` | ✅ | 点赞 / 取消点赞 |
| PUT / DELETE | `/answers/{id}/favorite` | ✅ | 收藏 / 取消收藏 |
| GET | `/categories` | | 分类列表（含问题数） |
| GET | `/tags` | | 热门标签 |
| GET | `/search` | | 搜索问题与回答 |
| GET | `/users/{id}` | | 用户主页 + 统计 |
| GET | `/users/{id}/questions` | | 某用户的问题 |
| GET | `/users/{id}/answers` | | 某用户的回答 |
| GET | `/me/favorites` | ✅ | 我的收藏 |
| GET | `/api/v1/health` | | 健康检查（注意含前缀） |
| GET | `/` | | 服务信息（注意不含前缀） |

---

## 4. 认证

### 4.1 POST /auth/register —— 注册

注册成功后**直接返回令牌**，前端无需再调一次登录接口。

请求体：

| 字段 | 类型 | 必填 | 规则 |
| --- | --- | --- | --- |
| `username` | string | ✅ | 3-20 位字母 / 数字 / 下划线；不区分大小写唯一；不能是系统保留字（`me`、`root`、`system`、`anonymous`、`mucqa`、`null`、`undefined`） |

| `email` | string | ✅ | 合法邮箱，会统一转成小写；不区分大小写唯一 |
| `password` | string | ✅ | 至少 8 位，必须同时包含字母和数字，不能是常见弱口令 |
| `nickname` | string | | 昵称，不超过 30 字；不传则用用户名 |

```json
{ "username": "demo_xuemei", "email": "xuemei@example.com", "password": "Demo12345" }
```

响应 `201`：

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiaWF0IjoxNzkxOTk4NTk3LCJleHAiOjE3OTI2MDMzOTcsImp0aSI6ImMyZGY2OGIxZDQ4MDRhNjQ4MDEzNzJmY2RhYzY2MGIwIiwidXNlcm5hbWUiOiJkZW1vX3h1ZW1laSIsInJvbGUiOiJzdHVkZW50In0.W2TViQmKSF5Bqoj3KSGqBBhd_hnVHm26tR3-s2Gou0c",
  "token_type": "Bearer",
  "expires_in": 604800,
  "user": {
    "id": 1,
    "username": "demo_xuemei",
    "nickname": "demo_xuemei",
    "avatar_url": null,
    "bio": null,
    "role": "student",
    "created_at": "2026-10-14T17:23:17.183827Z",
    "email": "xuemei@example.com",
    "is_active": true,
    "questions_count": 0,
    "answers_count": 0,
    "favorites_count": 0
  }
}
```

> `expires_in` 单位是**秒**（默认 604800 秒 = 7 天）。响应中永远不包含密码或密码哈希。

失败：用户名 / 邮箱重复 → `409 conflict`；用户名、邮箱或密码不合规 → `422 validation_error`。

### 4.2 POST /auth/login —— 登录

`identifier`、`username`、`email` 三选一，配合 `password` 使用。

```json
{ "identifier": "demo_xuemei", "password": "Demo12345" }
```

也可以写成 `{"username": "demo_xuemei", "password": "Demo12345"}`
或 `{"email": "xuemei@example.com", "password": "Demo12345"}`。

响应 `200` 与注册一致（`access_token` + `user`）。

失败：账号不存在或密码错误 → `401 unauthorized`，且两种情况**提示完全一致**，避免被用来枚举账号。

### 4.3 GET /auth/me —— 当前用户

需要登录。响应 `200`：

```json
{
  "id": 1,
  "username": "demo_xuemei",
  "nickname": "demo_xuemei",
  "avatar_url": null,
  "bio": null,
  "role": "student",
  "created_at": "2026-10-14T17:23:30.016077Z",
  "email": "xuemei@example.com",
  "is_active": true,
  "questions_count": 0,
  "answers_count": 0,
  "favorites_count": 0
}
```

### 4.4 PATCH /auth/me —— 更新资料

只允许改 `nickname`、`bio`、`avatar_url`，未传字段保持不变；
传 `email` / `username` / `role` 会被忽略（防止越权改账号）。

```json
{ "nickname": "小鹿", "bio": "新闻传播学院大二", "avatar_url": "https://example.com/a.png" }
```

规则：昵称至少 2 字、最多 30 字；简介最多 200 字；头像地址必须以 `http://` 或 `https://` 开头
（`javascript:` 这类会被拒为 422）。

### 4.5 PUT /auth/password —— 修改密码

```json
{ "old_password": "Demo12345", "new_password": "NewPass45678" }
```

* 当前密码错误 → `400 invalid_password`
* 新旧密码相同 → `422 validation_error`
* 新密码不满足强度 → `422 validation_error`

响应 `200`：`{"message": "密码修改成功，请使用新密码重新登录"}`

> 令牌是无状态的（JWT），修改密码不会让已签发的令牌立刻失效。

---

## 5. 问题

### 5.1 POST /questions —— 发布问题（需要登录）

| 字段 | 类型 | 必填 | 规则 |
| --- | --- | --- | --- |
| `title` | string | ✅ | 4-100 字 |
| `content` | string | ✅ | 5-5000 字 |
| `category_id` | int | | 与 `category_slug` 二选一 |
| `category_slug` | string | | 推荐用 slug，如 `course-selection` |
| `tags` | string[] | | 最多 5 个，每个不超过 20 字；可带 `#` 前缀，会自动去掉并去重 |

```json
{
  "title": "专业选修课应该按兴趣选还是按给分选？",
  "content": "下学期要选专业选修课了，学长学姐有的说按兴趣选更容易坚持，也有人说按给分选能保住绩点。大家都是怎么权衡的？",
  "category_slug": "course-selection",
  "tags": ["选课", "绩点"]
}
```

响应 `201`（`QuestionDetail`）：

```json
{
  "id": 1,
  "title": "专业选修课应该按兴趣选还是按给分选？",
  "content": "下学期要选专业选修课了，学长学姐有的说按兴趣选更容易坚持，也有人说按给分选能保住绩点。大家都是怎么权衡的？",
  "author": { "id": 1, "username": "demo_xuemei", "nickname": "demo_xuemei", "avatar_url": null },
  "category": {
    "id": 2,
    "slug": "course-selection",
    "name": "选课经验",
    "description": "选课建议与课程评价",
    "sort_order": 20,
    "questions_count": 0
  },
  "tags": ["绩点", "选课"],
  "views_count": 1,
  "answers_count": 1,
  "likes_count": 1,
  "favorites_count": 1,
  "is_solved": false,
  "accepted_answer_id": null,
  "is_liked": true,
  "is_favorited": true,
  "created_at": "2026-10-14T17:23:17.274691Z",
  "updated_at": "2026-10-14T17:23:17.276041Z"
}
```

> `is_liked` / `is_favorited` 只在**登录**时返回真实值；未登录时为 `null`，前端据此决定点赞按钮的初始状态。
> `tags` 按名称升序返回。

### 5.2 GET /questions —— 问题列表（无需登录）

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `q` | string | | 关键词，同时匹配标题与正文（`%`、`_` 会被当普通字符处理） |
| `category` | string | | 分类 slug |
| `category_id` | int | | 分类 ID（与 `category` 二选一） |
| `tag` | string | | 标签名，不区分大小写 |
| `author_id` | int | | 只看某位用户的问题 |
| `is_solved` | bool | | `true` 只看已解决，`false` 只看未解决 |
| `only_unanswered` | bool | `false` | 只看还没有回答的问题 |
| `sort` | string | `newest` | 见 2.2 |
| `page` | int | `1` | 从 1 开始 |
| `page_size` | int | `20` | 上限 100 |

示例：`GET /api/v1/questions?category=course-selection&sort=hottest&page=1&page_size=20`

响应 `200`（`Page<QuestionBrief>`，列表项不含完整正文，只有 `content_preview`）：

```json
{
  "items": [
    {
      "id": 1,
      "title": "专业选修课应该按兴趣选还是按给分选？",
      "content_preview": "下学期要选专业选修课了，学长学姐有的说按兴趣选更容易坚持，也有人说按给分选能保住绩点。大家都是怎么权衡的？",
      "author": { "id": 1, "username": "demo_xuemei", "nickname": "demo_xuemei", "avatar_url": null },
      "category": { "id": 2, "slug": "course-selection", "name": "选课经验", "description": "选课建议与课程评价", "sort_order": 20, "questions_count": 0 },
      "tags": ["绩点", "选课"],
      "views_count": 1,
      "answers_count": 1,
      "likes_count": 1,
      "favorites_count": 1,
      "is_solved": false,
      "accepted_answer_id": null,
      "created_at": "2026-10-14T17:23:17.274691Z",
      "updated_at": "2026-10-14T17:23:17.276041Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "pages": 1,
  "has_prev": false,
  "has_next": false
}
```

### 5.3 GET /questions/{question_id} —— 问题详情

无需登录。**每次调用浏览量 +1**。响应结构同 5.1。

不存在 → `404 not_found`。

### 5.4 PATCH /questions/{question_id} —— 修改问题

仅**提问者本人或管理员**。只传需要修改的字段，未传字段保持不变。

```json
{ "title": "修改后的标题", "category_slug": "exam-prep", "tags": ["复习"] }
```

> `tags` 是整体替换：传了就完全覆盖原标签；传空数组 `[]` 表示清空标签。

越权 → `403 forbidden`；不存在 → `404 not_found`。

### 5.5 DELETE /questions/{question_id} —— 删除问题

仅提问者本人或管理员。成功返回 `204 No Content`（无响应体）。
问题下的回答、点赞、收藏会一并删除。

### 5.6 点赞与收藏（都需要登录）

| 接口 | 说明 |
| --- | --- |
| `PUT /questions/{id}/like` | 点赞（幂等） |
| `DELETE /questions/{id}/like` | 取消点赞（幂等） |
| `PUT /questions/{id}/favorite` | 收藏（幂等） |
| `DELETE /questions/{id}/favorite` | 取消收藏（幂等） |

“幂等”指重复调用不会重复计数：重复点赞返回的计数不变，重复取消也不会变成负数。

点赞响应 `200`：

```json
{ "liked": true, "likes_count": 1 }
```

收藏响应 `200`：

```json
{ "favorited": true, "favorites_count": 1 }
```

### 5.7 POST /questions/{id}/solve —— 标记已解决

仅提问者本人或管理员。响应 `200`，返回问题详情，`is_solved` 变为 `true`。

### 5.8 DELETE /questions/{id}/solve —— 取消已解决

响应 `200`，`is_solved` 变为 `false`。

### 5.9 POST /questions/{id}/accept —— 采纳回答

仅提问者本人或管理员。请求体：

```json
{ "answer_id": 1 }
```

响应 `200`，返回问题详情，其中：

```json
{ "accepted_answer_id": 1, "is_solved": true }
```

业务规则：

* 采纳后问题自动标记为 `is_solved = true`
* 同一问题最多只有一个采纳回答，重新采纳会自动取消上一个
* 采纳的回答所属问题不是当前问题 → `400 answer_question_mismatch`
* 回答不存在 → `404 not_found`

### 5.10 DELETE /questions/{id}/accept —— 取消采纳

响应 `200`：`accepted_answer_id` 变为 `null`，`is_solved` 变为 `false`。
当前没有采纳任何回答时 → `400 no_accepted_answer`。

---

## 6. 回答

### 6.1 GET /questions/{question_id}/answers —— 回答列表（无需登录）

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `sort` | string | `oldest` | `oldest` / `newest` / `hottest` |
| `page` | int | `1` | |
| `page_size` | int | `20` | 上限 100 |

响应 `200`（结构与通用分页略有不同，额外带上问题信息，方便前端直接渲染标题）：

```json
{
  "question_id": 1,
  "question_title": "专业选修课应该按兴趣选还是按给分选？",
  "items": [
    {
      "id": 1,
      "question_id": 1,
      "content_preview": "我的做法是：先确定自己后面想做的方向，再在方向内挑给分相对友好的课。完全不感兴趣的课即使给分高，学期末也很难投入时间。",
      "author": { "id": 2, "username": "demo_xuezhang", "nickname": "demo_xuezhang", "avatar_url": null },
      "likes_count": 0,
      "is_accepted": false,
      "created_at": "2026-10-14T17:23:17.276041Z",
      "updated_at": "2026-10-14T17:23:17.276041Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "pages": 1,
  "has_prev": false,
  "has_next": false,
  "accepted_answer_id": null
}
```

`hottest` 的排序规则是：采纳的回答优先，其次按点赞数，最后按发布时间升序。

### 6.2 POST /questions/{question_id}/answers —— 发布回答（需要登录）

```json
{ "content": "我的做法是：先确定自己后面想做的方向，再在方向内挑给分相对友好的课。" }
```

`content` 为 2-5000 字。发布成功后问题的 `answers_count` 自动 +1。

响应 `201`：

```json
{
  "id": 1,
  "question_id": 1,
  "content": "我的做法是：先确定自己后面想做的方向，再在方向内挑给分相对友好的课。完全不感兴趣的课即使给分高，学期末也很难投入时间。",
  "author": { "id": 2, "username": "demo_xuezhang", "nickname": "demo_xuezhang", "avatar_url": null },
  "likes_count": 0,
  "is_accepted": false,
  "is_liked": false,
  "created_at": "2026-10-14T17:23:30.101360Z",
  "updated_at": "2026-10-14T17:23:30.101360Z"
}
```

问题不存在 → `404 not_found`。

### 6.3 GET /answers/{answer_id} —— 回答详情（无需登录）

返回结构同上（`is_liked` 仅登录时返回真实值）。

### 6.4 PATCH /answers/{answer_id} —— 修改回答

仅回答作者本人或管理员。请求体 `{"content": "更新后的回答内容"}`，响应 `200` 返回回答详情。

### 6.5 DELETE /answers/{answer_id} —— 删除回答

仅回答作者本人或管理员。成功 `204`，无响应体，并自动把问题的 `answers_count` 减 1。
若删掉的正是被采纳的回答，问题的 `accepted_answer_id` 会被清空，但**保留** `is_solved` 状态
（是否已解决由提问者决定）。

### 6.6 回答的点赞与收藏（需要登录）

与问题一致：`PUT/DELETE /answers/{id}/like`、`PUT/DELETE /answers/{id}/favorite`。

---

## 7. 分类、标签与搜索

### 7.1 GET /categories —— 分类列表（无需登录）

响应 `200`：分类数组，含每个分类下的问题数量，可直接用于筛选器。

```json
[
  { "id": 1, "slug": "course-study", "name": "课程学习", "description": "专业课程学习与作业答疑", "sort_order": 10, "questions_count": 0 },
  { "id": 2, "slug": "course-selection", "name": "选课经验", "description": "选课建议与课程评价", "sort_order": 20, "questions_count": 0 }
]
```

### 7.2 GET /tags —— 热门标签（无需登录）

参数 `limit`（1-50，默认 20）。响应 `200`：

```json
[ { "name": "选课", "questions_count": 12 }, { "name": "绩点", "questions_count": 5 } ]
```

### 7.3 GET /search —— 搜索（无需登录）

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `q` | string | ✅ | 1-100 字关键词；问题匹配标题与正文，回答只匹配正文 |
| `type` | string | | `all`（默认）/ `question` / `answer` |
| `page` | int | | |
| `page_size` | int | | |

响应 `200`：问题与回答各返回一个分页对象。

```json
{
  "query": "专业选",
  "questions": { "items": [ { "id": 1, "title": "专业选修课应该按兴趣选还是按给分选？" } ], "total": 1, "page": 1, "page_size": 20, "pages": 1, "has_prev": false, "has_next": false },
  "answers": { "items": [], "total": 0, "page": 1, "page_size": 20, "pages": 0, "has_prev": false, "has_next": false }
}
```

> 示例中的 `items` 做了省略，实际字段与 5.2 / 6.1 的列表项一致。
> 缺少 `q` 时返回 `422 validation_error`。

---

## 8. 用户与“我的”

### 8.1 GET /users/{user_id} —— 用户主页（无需登录）

响应 `200`（公开资料，**不含邮箱**）：

```json
{
  "id": 2,
  "username": "demo_xuezhang",
  "nickname": "demo_xuezhang",
  "avatar_url": null,
  "bio": "计算机科学与技术 · 大三，熟悉选课与培养方案。",
  "role": "student",
  "created_at": "2026-10-14T17:23:17.200000Z",
  "questions_count": 3,
  "answers_count": 5,
  "likes_received": 8,
  "favorites_count": 2
}
```

用户不存在 → `404 not_found`。

### 8.2 GET /users/{user_id}/questions —— 某用户发布的问题

支持 `sort`（默认 `newest`）、`page`、`page_size`，响应为 `Page<QuestionBrief>`。

### 8.3 GET /users/{user_id}/answers —— 某用户发布的回答

支持 `page`、`page_size`，响应为 `Page<AnswerBrief>`。

### 8.4 GET /me/favorites —— 我的收藏（需要登录）

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `target_type` | string | `question` / `answer` / `all`（不传等于 `all`） |
| `page` / `page_size` | int | 分页 |

响应 `200`：

```json
{
  "items": [
    {
      "favorite_id": 1,
      "target_type": "question",
      "target_id": 1,
      "title": "专业选修课应该按兴趣选还是按给分选？",
      "content_preview": "下学期要选专业选修课了，学长学姐有的说按兴趣选更容易坚持，也有人说按给分选能保住绩点。大家都是怎么权衡的？",
      "question_id": 1,
      "author_username": "demo_xuemei",
      "author_nickname": "demo_xuemei",
      "created_at": "2026-10-14T17:23:17.276710Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "pages": 1,
  "has_prev": false,
  "has_next": false
}
```

> 收藏回答时，`target_id` 是回答 ID，而 `question_id` / `title` 指向它所属的问题，
> 便于前端直接跳转到问题页并定位回答。

---

## 9. 系统接口

### 9.1 GET /api/v1/health —— 健康检查

注意：这个接口带 `/api/v1` 前缀。

```json
{
  "status": "ok",
  "app": "MUC_QA 校园学习与生活问答交流平台 API",
  "version": "1.0.0",
  "environment": "development",
  "database": { "backend": "sqlite", "location": "D:\\...\\backend\\data\\muc_qa.db", "ok": true },
  "time": "2026-10-14T17:23:30.123456Z"
}
```

数据库不可用时返回 `503`，`status` 为 `degraded`。

### 9.2 GET / —— 服务信息

不含 `/api/v1` 前缀，返回服务名、版本与文档地址。

---

## 10. 前端调用示例（JavaScript）

```javascript
const BASE = "http://127.0.0.1:8000/api/v1";

async function request(path, { method = "GET", body, token } = {}) {
  const headers = { Accept: "application/json" };
  if (body) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 204) return null;

  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data?.error?.message || "请求失败");
    error.code = data?.error?.code;
    error.status = response.status;
    error.details = data?.error?.details;
    throw error;
  }
  return data;
}

// 1) 注册并拿到令牌
const { access_token } = await request("/auth/register", {
  method: "POST",
  body: { username: "demo_xuemei", email: "xuemei@example.com", password: "Demo12345" },
});

// 2) 发问题
const question = await request("/questions", {
  method: "POST",
  token: access_token,
  body: {
    title: "专业选修课应该按兴趣选还是按给分选？",
    content: "想听听大家的经验。",
    category_slug: "course-selection",
    tags: ["选课"],
  },
});

// 3) 列表 + 筛选 + 分页
const page = await request("/questions?category=course-selection&sort=hottest&page=1&page_size=20");

// 4) 点赞（幂等，可重复调用）
const { liked, likes_count } = await request(`/questions/${question.id}/like`, {
  method: "PUT",
  token: access_token,
});

// 5) 采纳回答
await request(`/questions/${question.id}/accept`, {
  method: "POST",
  token: access_token,
  body: { answer_id: 1 },
});
```

对应的 curl 示例：

```bash
# 登录
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d "{\"identifier\":\"demo_xuemei\",\"password\":\"Demo12345\"}"

# 带令牌查询
curl "http://127.0.0.1:8000/api/v1/questions?sort=newest&page=1&page_size=10" \
  -H "Authorization: Bearer <access_token>"
```
