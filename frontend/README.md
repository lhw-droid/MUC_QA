# MUC_QA 前端

校园问答网站的页面、样式与交互代码。原生 HTML / CSS / JavaScript，**没有构建步骤**，
直接用浏览器打开或起一个静态服务器即可。

## 文件

| 文件 | 说明 |
| --- | --- |
| `app.html` | 真正的单页应用（顶栏、路由容器、登录弹窗） |
| `app.js` | 全部前端逻辑：hash 路由、接口调用、个人演示模式 |
| `style.css` | 全站样式（含移动端断点） |
| `index.html` | 跳转页，自动进入 `app.html` 并保留 hash |

## 运行

1. 先启动后端（见 [`../backend/README.md`](../backend/README.md)），默认监听 `127.0.0.1:8000`。
2. 在本目录起一个静态服务器：

   ```powershell
   python -m http.server 5500
   ```

3. 打开 <http://127.0.0.1:5500/app.html>。

> 直接双击 `app.html`（`file://`）也能用，但没有后端时会进入个人演示模式。

## 接口契约（以后端为准）
从 `5500` 端口打开网页时，前端默认请求 `http://当前网页主机名:8000/api/v1`。
例如手机打开 `http://电脑IP:5500/app.html`，接口就指向 `http://电脑IP:8000/api/v1`。
如果设置了 `window.MUC_QA_API`，则优先使用该地址。字段名与参数名严格按
`backend/app/schemas/` 的定义：

| 场景 | 前端调用 |
| --- | --- |
| 登录 / 注册 | `POST /auth/login`、`POST /auth/register`（返回 `access_token` + `user`） |
| 当前用户 / 更新资料 | `GET /auth/me`、`PATCH /auth/me`（`nickname`、`bio`、`avatar_url`） |
| 分类 | `GET /categories`（下拉框用 `slug`，显示 `name`） |
| 问题列表 | `GET /questions?q=&category=<slug>&sort=&page=&page_size=` |
| 问题详情 | `GET /questions/{id}` |
| 发布 / 修改 / 删除问题 | `POST /questions`、`PATCH /questions/{id}`、`DELETE /questions/{id}` |
| 回答列表 / 发布 | `GET /questions/{id}/answers?page=&page_size=`、`POST /questions/{id}/answers` |
| 修改 / 删除回答 | `PATCH /answers/{id}`、`DELETE /answers/{id}` |
| 点赞 / 收藏 | `PUT` 或 `DELETE` `/questions/{id}/like`、`/favorite`、`/answers/{id}/like`、`/favorite` |
| 已解决 / 采纳 | `POST` 或 `DELETE` `/questions/{id}/solve`、`/accept`（采纳要传 `{answer_id}`） |
| 我的收藏 | `GET /me/favorites?target_type=question|answer|all&page=&page_size=` |
| 我的提问 / 回答 | `GET /users/{id}/questions?page=&page_size=&sort=`、`GET /users/{id}/answers?page=&page_size=` |
| 搜索 | `GET /search?q=&type=all|question|answer&page=&page_size=` |

要点：

* 问题正文是 `content`（不是 `body`），分类是对象 `category: {id, slug, name, …}`，
  作者是对象 `author: {id, username, nickname, …}`。
* 计数字段是 `answers_count`、`likes_count`、`favorites_count`、`views_count`；
  状态字段是 `is_solved`、`is_liked`、`is_favorited`。
* 列表参数是 `page_size`（不是 `size`）；分类筛选传 **slug**（如 `course-study`）。
* 错误统一为 `{"error": {"code", "message", "details"}}`，前端会显示 `message`。

## 搜索

首页搜索框：

* **有关键词**时调用 `GET /search`，一次拿到问题和回答两组结果，页面分两块展示，
  并可用“全部内容 / 只看问题 / 只看回答”切换 `type`。
* **没有关键词**时调用 `GET /questions` 做分类浏览，支持分类与排序。
* `/search` 本身不支持分类和排序，所以这两项只在浏览模式生效；搜索模式下会给出提示。

## 两种运行模式

* **连接后端**：启动时探测 `/api/v1/health`，成功则所有数据走真实接口。
* **个人演示**：页面未尝试连接后端，或后端健康检查未通过时自动启用。页面使用
  `localStorage['muc_qa_demo']` 模拟主要接口，包含内置问题和标注过的参考回答。
  在演示模式中新增或修改的数据只保存在当前浏览器，其他设备看不到，也不会写入后端数据库。
  
  | 功能 | Netlify 个人演示 | 连接后端 |
  | --- | --- | --- |
  | 问题、回答、点赞、收藏 | 保存在当前浏览器 |保存在后端数据库 |
  | 留言 / 追问 | 可用，仅当前浏览器可见 | 暂不可用 |
  | 回答来源信息 | 可填写，仅当前浏览器保存 | 暂不可用 |

## 单元测试

需要 Node.js 18+，不需要安装第三方依赖。在 `frontend` 目录执行：

```powershell
node tests/app.unit.test.js
```

或：

```powershell
npm test
```

- 测试代码：[`tests/app.unit.test.js`](tests/app.unit.test.js)
- 测试用例：[`../docs/testing/frontend-unit-test-cases.md`](../docs/testing/frontend-unit-test-cases.md)
- 测试结果：[`../docs/testing/frontend-unit-test-results.md`](../docs/testing/frontend-unit-test-results.md)

## 已知限制

* 后端 `AnswerBrief` 只返回 `content_preview`（120 字摘要），详情页为了显示完整回答，
  会对当前页的每条回答额外请求一次 `GET /answers/{id}`（每页 10 条，最多 10 个请求）。
* 编辑问题/回答使用浏览器 `prompt`，只改标题和正文，分类与标签暂不支持在页面上修改。
* 问题和回答可以分别收藏。收藏列表中的“查看详细回答”会加载对应的回答页。
* 回答来源字段和留言追问仅在个人演示模式可用。完整后端目前没有对应字段或接口。
* 后端需要在 `MUC_QA_CORS_ORIGINS` / `MUC_QA_CORS_ORIGIN_REGEX` 中放行前端地址；
  默认配置已允许本机任意端口。
