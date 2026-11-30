# MUC_QA 校园问答平台雏形

独立演示网站，包含手机和电脑布局、FastAPI 后端、SQLite 数据库及 120 条演示问题。没有覆盖已有 GitHub 仓库文件。前端通过“发现、提问、收藏、我的”四个入口切换视图，问题有独立详情视图。

只启动网页服务时，页面进入**个人演示模式**，可以直接试用主要操作。此时数据保存在当前浏览器，其他同学看不到。启动后端并刷新网页后，顶部显示“连接后端”，数据改存 SQLite。两种模式的数据互不相通。

## 运行

需要 Python 3.11 或更新版本。在 PowerShell 中：

```powershell
cd D:\MUC_QA_prototype\backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn main:app --reload
```

另开一个 PowerShell 窗口：

```powershell
cd D:\MUC_QA_prototype\frontend
py -m http.server 5500
```

打开 http://127.0.0.1:5500 ，首页会自动进入新版页面。接口文档在 http://127.0.0.1:8000/docs 。数据库文件首次启动后出现在 backend/muc_qa.db。

## 导入 120 条演示问题

保持后端所在 PowerShell 窗口运行，另开一个窗口，在 `backend` 目录执行：

```powershell
cd D:\MUC_QA_prototype\backend
.venv\Scripts\Activate.ps1
python seed.py
```

刷新前端页面即可看到示例。脚本可重复运行，只补充缺失的演示问题，不会重复插入或删除用户内容。演示账号为 `demo_student`，密码是随机生成且不显示，因此无法用它登录；需要操作时请注册自己的账号。120 条均是**待回答的演示提问**，不包含伪造的学校官方答复。

## 功能

- 注册、登录、密码 PBKDF2 哈希、七天有效期 JWT
- 问题发布、查看、编辑、删除，分类与关键词搜索、分页、排序
- 回答发布、查看、编辑、删除；可填写来源名称、来源链接、适用范围和信息日期
- 收藏、点赞、标记已解决、采纳回答
- SQLite 持久化，自动建表，外键约束；120 条演示问题按 12 个分类整理
- CORS 配置，FastAPI 自动接口文档

前端提供“发现、提问、收藏、我的”、问题详情、回答、收藏、点赞、采纳、已解决，以及自己问题和回答的编辑与删除。手机底部提供主要导航。

## 项目状态与后续集成

当前雏形只连接 SQLite；切 PostgreSQL 需要改数据库访问层，不能只修改环境变量。正式部署前须设置强随机 `MUC_QA_SECRET_KEY`。这份独立雏形不是先前 v2 后端的直接升级版；要与先前完整后端保持接口一致，需要先把那份源码放入当前工作区进行对照整合。

实际接口与权限规则见 [docs/API.md](docs/API.md)，总结中的需求与当前完成情况见 [docs/需求对照.md](docs/需求对照.md)。公开体验站仍是浏览器内演示，不提供同学之间共享的数据。手机访问当前 `chatgpt.site` 链接可能受访问网络影响，需要在目标手机网络上验证。

演示问题主题参考中央民族大学公开的[迎新报到攻略](https://yx.muc.edu.cn/bks/)、[图书馆入馆教育](https://yx.muc.edu.cn/bks/baodaoxuzhi/ruxuejiaoyu/haidianxiaoqu/)和[校园卡服务说明](https://met.muc.edu.cn/info/1027/1127.htm)。问题文本为原创概括，不代表官方通知；校区、时间和办理流程请以最新官方页面为准。

建议先在 GitHub 新建 `feature/full-prototype` 分支，把此目录内容复制入仓库，经队友查看后再合并。不要提交 `.env`、`.venv` 或 `*.db`。

## 验证状态

已通过后端自动化测试：匿名浏览、两名用户的提问与回答、来源字段、作者权限、采纳回答，以及旧 SQLite 回答记录的字段迁移。前端脚本已通过语法检查。公开站点的手机真机访问与完整浏览器联调仍需验证。
