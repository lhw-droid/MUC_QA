# MUC_QA 校园问答平台

前端提供电脑版和手机布局，完整 FastAPI 后端位于 `backend/app/`。前端通过“发现、提问、收藏、我的”四个入口切换视图，问题有独立详情视图。

只启动网页服务时，页面进入**个人演示模式**，可以直接试用主要操作。此时数据保存在当前浏览器，其他同学看不到。启动后端并刷新网页后，顶部显示“连接后端”，数据改存 SQLite。两种模式的数据互不相通。

## 运行

需要 Python 3.11 或更新版本。在 PowerShell 中：

```powershell
cd D:\MUC_QA_prototype\backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python run.py
```

另开一个 PowerShell 窗口：

```powershell
cd D:\MUC_QA_prototype\frontend
py -m http.server 5500
```

打开 http://127.0.0.1:5500 ，接口文档在 http://127.0.0.1:8000/docs 。默认的 SQLite 数据库位于 `backend/data/muc_qa.db`。

## 局域网手机体验

一台电脑运行前端、后端和数据库；手机与这台电脑连接同一个允许设备互访的网络。运行后端的电脑用 `ipconfig` 查询当前 Wi-Fi 的 IPv4 地址，以下称为“电脑IP”。

1. 在 `backend` 文件夹将 `.env.example` 复制为 `.env`。在 `.env` 中把 `MUC_QA_HOST` 改为 `0.0.0.0`，并在原有 `MUC_QA_CORS_ORIGINS` 一行末尾追加 `,http://电脑IP:5500`。每台电脑填自己的 IP；不要上传 `.env`。
2. 在 `backend` 文件夹运行 `.\.venv\Scripts\python.exe run.py`，保持终端开着。
3. 另开终端，进入 `frontend` 文件夹，运行 `python -m http.server 5500 --bind 0.0.0.0`，也保持终端开着。
4. 手机先访问 `http://电脑IP:8000/api/v1/health`，确认 `status` 为 `ok`、`database.ok` 为 `true`；再访问 `http://电脑IP:5500/app.html`。这里的 `/app.html` 是因为网页服务从 `frontend` 文件夹启动。如果用 Live Server 从项目根目录启动，路径则是 `/frontend/app.html`。
5. 手机打不开时，依次检查 IP、网址路径和两个终端。只有确认请求被 Windows 防火墙拦截时，才在运行服务的电脑上放行 8000、5500 端口。测试请使用单独创建的账号和密码。

## 演示数据

个人演示模式自带问题与参考回答。需要向完整后端写入测试示例时，请参见 [后端运行说明](backend/README.md)。根目录的 `backend/seed.py` 属于旧版简化后端。

## 功能

- 注册、登录和个人资料
- 问题发布、查看、编辑、删除，分类与关键词搜索、分页、排序
- 回答发布、查看、编辑、删除。来源字段和留言追问目前仅在个人演示模式可用
- 收藏、点赞、标记已解决、采纳回答
- 默认使用 SQLite，支持数据库迁移
- CORS 配置，FastAPI 自动接口文档

前端提供“发现、提问、收藏、我的”、问题详情、回答、收藏、点赞、采纳、已解决，以及自己问题和回答的编辑与删除。手机底部提供主要导航。

## 接口与部署

当前前端以 [完整后端 API](backend/docs/API.md) 为准，前端请求与调试方式见 [前端说明](frontend/README.md)。公开静态体验站的数据保存在各自的浏览器中。

演示问题主题参考中央民族大学公开的[迎新报到攻略](https://yx.muc.edu.cn/bks/)、[图书馆入馆教育](https://yx.muc.edu.cn/bks/baodaoxuzhi/ruxuejiaoyu/haidianxiaoqu/)和[校园卡服务说明](https://met.muc.edu.cn/info/1027/1127.htm)。问题文本为原创概括，不代表官方通知；校区、时间和办理流程请以最新官方页面为准。
