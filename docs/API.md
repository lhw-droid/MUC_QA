# MUC_QA 接口约定

本文件记录当前 FastAPI 雏形实际提供的接口。所有路径以 `/api/v1` 开头；成功响应为 JSON，删除成功返回 HTTP 204。请求和响应使用 UTF-8 JSON。需要登录的接口在请求头携带 `Authorization: Bearer <access_token>`。

## 权限规则

| 操作 | 未登录访客 | 已登录用户 |
| --- | --- | --- |
| 浏览、搜索问题和查看回答 | 可以 | 可以 |
| 发布问题或回答 | 不可以 | 可以 |
| 编辑、删除内容 | 不可以 | 仅本人内容 |
| 采纳回答、标记已解决 | 不可以 | 仅问题作者 |
| 收藏、点赞 | 不可以 | 可以 |

## 账户

| 方法 | 路径 | 请求体 | 结果 |
| --- | --- | --- | --- |
| POST | `/auth/register` | `username`, `email`, `password` | 201，用户 ID 与用户名 |
| POST | `/auth/login` | `username`, `password` | 200，`access_token` 和用户信息 |
| GET | `/me` | 无 | 当前用户 |

退出登录由前端清除保存的令牌完成。当前令牌在签发后七天内有效，后端没有令牌撤销接口。

## 问题

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/questions` | 问题列表；支持 `q`、`category`、`sort`、`page`、`size` |
| POST | `/questions` | 创建问题；请求体 `title`、`body`、`category` |
| GET | `/questions/{id}` | 问题详情 |
| PUT | `/questions/{id}` | 作者修改问题 |
| DELETE | `/questions/{id}` | 作者删除问题及其回答 |
| POST | `/questions/{id}/resolve` | 作者标记已解决 |
| POST | `/questions/{id}/accept/{answer_id}` | 作者采纳该问题下的回答 |
| POST | `/questions/{id}/favorite` | 收藏或取消收藏 |
| GET | `/me/favorites` | 当前用户的收藏 |

`sort` 可选 `newest`、`oldest`、`most_answered`，默认最新。页码从 1 开始；每页 1 至 100 条。列表响应包含 `items`、`total`、`page`、`size`。

## 回答与来源

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/questions/{id}/answers` | 查看回答，无需登录 |
| POST | `/questions/{id}/answers` | 登录后提交回答 |
| PUT | `/answers/{id}` | 作者修改自己的回答 |
| DELETE | `/answers/{id}` | 作者删除自己的回答 |
| POST | `/answers/{id}/like` | 点赞或取消点赞 |

提交或修改回答时，请求体包含必填 `body` 和以下可选字段：

| 字段 | 含义 | 示例 |
| --- | --- | --- |
| `source_name` | 来源名称 | 中央民族大学教务处 |
| `source_url` | 来源网页，限 HTTP 或 HTTPS | `https://...` |
| `applicable_scope` | 信息适用范围 | 2026级本科生、海淀校区 |
| `information_updated_at` | 来源信息日期，格式 YYYY-MM-DD | 2026-10-18 |

回答响应还包含创建时间 `created_at`、编辑时间 `updated_at` 和点赞数 `likes`。来源字段由用户填写，不代表平台已经核实。

## 错误约定

FastAPI 校验失败返回 422；未登录或令牌失效返回 401；无权修改返回 403；内容不存在返回 404；用户名或邮箱重复返回 409。错误 JSON 使用 `detail` 字段。

互动接口采用“再次请求即取消”的切换语义，前端不应在网络失败时假定操作成功。
