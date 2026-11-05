# MUC_QA 后端（FastAPI）

中央民族大学校园学习与生活问答交流平台（MUC_QA）的后端接口服务。

覆盖功能：注册登录、令牌鉴权、问题增删改查、分类 / 关键词 / 标签筛选、排序与分页、
回答管理、点赞与收藏、已解决与采纳回答。

> 本目录是一个**自包含**的 `backend/` 包：整个目录复制到仓库根目录即可运行，
> 全部文件名都是新建的，不会覆盖仓库里已有的文件。
> 合并到 GitHub 的步骤见文末「如何更新到 GitHub 仓库」。

---

## 1. 功能一览

| 模块 | 能力 | 主要接口 |
| --- | --- | --- |
| 认证 Auth | 注册、登录、获取/更新个人资料、修改密码 | `/auth/register`、`/auth/login`、`/auth/me`、`/auth/password` |
| 鉴权 | `Authorization: Bearer <token>`，HS256 签名，含过期校验 | 全部需要登录的接口 |
| 问题 Questions | 发布 / 查看 / 修改 / 删除问题，浏览量统计 | `/questions`、`/questions/{id}` |
| 列表查询 | 关键词、分类、标签、作者、已解决、未回答筛选 | `GET /questions` |
| 排序分页 | 7 种排序 + 统一分页结构 | `GET /questions`、`/search` 等 |
| 回答 Answers | 发布 / 查看 / 修改 / 删除回答 | `/questions/{id}/answers`、`/answers/{id}` |
| 点赞 Likes | 问题与回答点赞、取消点赞（幂等） | `/questions/{id}/like`、`/answers/{id}/like` |
| 收藏 Favorites | 问题与回答收藏、我的收藏列表 | `/questions/{id}/favorite`、`/me/favorites` |
| 解决状态 Resolve | 标记已解决、采纳回答、取消采纳 | `/questions/{id}/solve`、`/questions/{id}/accept` |
| 分类与标签 | 9 个预置分类、热门标签 | `/categories`、`/tags` |
| 用户主页 | 公开资料 + 统计（提问数、回答数、获赞数） | `/users/{id}`、`/users/{id}/questions` |
| 搜索 Search | 同时搜索问题与回答，支持类型过滤 | `/search?q=` |
| 系统 | 健康检查、Swagger / ReDoc 文档 | `/api/v1/health`、`/docs` |

## 2. 技术选型

* **FastAPI** + **Uvicorn** + **Pydantic v2**：接口与参数校验
* **SQLite**：默认数据库，开箱即用、零配置（单文件，便于演示与答辩）
* **PostgreSQL**（可选）：写 `postgresql://` 连接串即可切换，业务代码无需改动，
  详见 [docs/PostgreSQL.md](docs/PostgreSQL.md)
* **hashlib.scrypt**：密码哈希（标准库，内存硬函数，每个密码独立随机盐）
* **自实现 JWT（HS256）**：令牌签发与校验（标准库 hmac / hashlib，不依赖 PyJWT）
* **标准库实现的 .env 读取**：不依赖 python-dotenv

因此运行时**只需要 3 个第三方包**（`fastapi`、`uvicorn`、`pydantic`），
无需安装 ORM、加密库、dotenv，`pip install` 更快、出错概率更低。

## 3. 目录结构

```
backend/
├── app/
│   ├── main.py                 # 应用入口：CORS、异常处理、路由注册
│   ├── api/
│   │   ├── deps.py             # 依赖注入：会话、当前登录用户、权限
│   │   └── v1/                 # 按业务拆分的路由：auth/questions/answers/...
│   ├── core/                   # 配置、错误、分页、密码哈希、令牌
│   ├── db/                     # 数据库连接、方言适配、迁移、初始化数据
│   ├── repositories/           # 数据访问层（纯 SQL）
│   ├── schemas/                # Pydantic 请求 / 响应模型
│   └── services/               # 业务逻辑（权限、校验、事务）
├── data/                       # SQLite 数据文件目录（.gitignore 已忽略 *.db）
├── docs/
│   ├── API.md                  # 接口文档（可直接给前端同学）
│   └── PostgreSQL.md           # 切换到 PostgreSQL 的操作手册
├── scripts/
│   ├── create_admin.py         # 创建 / 重置管理员账号
│   └── seed_demo.py            # 写入演示数据
├── tests/                      # 测试套件（unittest，无需 pytest）
├── .env.example                # 环境变量示例，复制为 .env 使用
├── .gitignore
├── requirements.txt            # 运行依赖（3 个包）
├── requirements-dev.txt        # 可选：pytest / httpx
├── requirements-postgres.txt   # 可选：使用 PostgreSQL 时安装 psycopg
└── run.py                      # 本地启动脚本
```

## 4. 环境要求

* **Python 3.10 或更高**（本包在 Python 3.14.7 上开发与测试通过）
* Windows / macOS / Linux 均可
* 不需要安装数据库服务（默认 SQLite）

检查版本：

```powershell
python --version
```

## 5. 快速开始（Windows + PyCharm）

### 方式一：PyCharm（推荐给不熟悉命令行的同学）

1. **打开项目**：PyCharm → `File` → `Open`，选择本目录 `backend`（或仓库根目录，然后右键
   把 `backend` 标记为 Sources Root）。
2. **配置解释器**：`File` → `Settings` → `Project: <你的项目>` → `Python Interpreter`
   → 右上角齿轮 → `Add` → `Virtualenv Environment` → `New environment`
   → 基础解释器选 Python 3.10+ → 确定。
3. **安装依赖**：PyCharm 底部打开 `Terminal`，执行：

   ```powershell
   pip install -r requirements.txt
   ```

   也可以在 `Settings` → `Python Interpreter` 里点 `+` 手动添加 `fastapi`、`uvicorn`、`pydantic`。
4. **准备配置文件**：把 `.env.example` 复制为 `.env`（可只做这一步，全部用默认值也能跑）：

   ```powershell
   Copy-Item .env.example .env
   ```
5. **运行**：右键 `run.py` → `Run 'run'`；或在 Terminal 执行：

   ```powershell
   python run.py
   ```
6. **打开文档**：浏览器访问 <http://127.0.0.1:8000/docs>

> 如果 PyCharm 报「模块找不到 app」，请确认工作目录是 `backend`：
> `Run` → `Edit Configurations` → `Working directory` 填本机的 `.../backend` 路径。

### 方式二：PowerShell / cmd 命令行

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1     # cmd 用: .venv\Scripts\activate.bat
pip install -r requirements.txt
Copy-Item .env.example .env      # cmd 用: copy .env.example .env
python run.py
```

启动成功后终端会显示：

```
Uvicorn running on http://127.0.0.1:8000
数据库已就绪：sqlite -> ...\backend\data\muc_qa.db
```

### 启动后自检

| 地址 | 说明 |
| --- | --- |
| <http://127.0.0.1:8000/api/v1/health> | 健康检查，返回数据库状态 |
| <http://127.0.0.1:8000/docs> | Swagger UI（可直接点按钮调接口） |
| <http://127.0.0.1:8000/redoc> | ReDoc 版接口文档 |
| <http://127.0.0.1:8000/openapi.json> | OpenAPI 规范，可导入 Postman / Apifox |

## 6. 在 /docs 里调用需要登录的接口

`/docs` 右上角有一个 **Authorize** 按钮（已配置 HTTPBearer 安全方案）：

1. 展开 `POST /api/v1/auth/register` → `Try it out` → 填用户名、邮箱、密码 → `Execute`；
   响应里的 `access_token` 就是令牌。
   （已经注册过的话用 `POST /api/v1/auth/login`，密码是 `Test12345` 之外的自己设置的密码。）
2. 复制 `access_token` 的值（形如 `eyJhbGciOi...`）。
3. 点右上角 `Authorize`，把令牌粘贴进去 → `Authorize` → `Close`。
   **不要**手动加 `Bearer ` 前缀，Swagger 会自动加。
4. 之后所有需要登录的接口都会自动带上该令牌。

用 curl / 前端调用时的格式：

```
Authorization: Bearer <access_token>
```

## 7. 演示数据与管理员账号

**演示数据**（可选，方便前端联调）：

```powershell
python scripts/seed_demo.py
```

或者把 `.env` 里的 `MUC_QA_SEED_DEMO_DATA` 改成 `true`，启动时自动写入。
写入的演示账号密码统一为 `Demo12345`，用户名分别是：

| 用户名 | 昵称 | 身份 |
| --- | --- | --- |
| `demo_xuezhang` | 学长阿泽 | 计算机学院大三 |
| `demo_xuemei` | 学妹小鹿 | 新闻传播学院大二 |
| `demo_teacher` | 辅导员助理 | 负责学院事务解答 |

演示数据包含若干问题、回答、点赞与一条已采纳的回答。

**管理员账号**：

```powershell
python scripts/create_admin.py --username admin --email admin@example.com
```

不传 `--password` 会自动生成随机强密码并打印；账号已存在时加 `--reset-password` 重置密码。
也可以在 `.env` 里配置 `MUC_QA_BOOTSTRAP_ADMIN_USERNAME` 等三项，启动时自动创建。

管理员可以修改 / 删除任何人的问题与回答。

## 8. 环境变量

复制 `.env.example` 为 `.env` 后按需修改；**所有变量都可以不配置**，不配置就用默认值。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MUC_QA_ENV` | `development` | 运行环境。非 development/test 时强制要求更换 `SECRET_KEY` |
| `MUC_QA_DEBUG` | `true` | 调试日志 |
| `MUC_QA_SECRET_KEY` | `dev-only-insecure-secret-change-me` | 令牌签名密钥，**生产必须替换** |
| `MUC_QA_ACCESS_TOKEN_EXPIRE_MINUTES` | `10080`（7 天） | 令牌有效期（分钟） |
| `MUC_QA_DATABASE_URL` | `sqlite:///data/muc_qa.db` | 数据库地址，相对路径以 `backend/` 为基准 |
| `MUC_QA_CORS_ORIGINS` | 本机 5173 / 3000 / 8080 / 5500 | 允许跨域的前端地址，逗号分隔 |
| `MUC_QA_CORS_ORIGIN_REGEX` | `^https?://(localhost\|127\.0\.0\.1)(:\d+)?$` | 额外正则，默认放行本机任意端口 |
| `MUC_QA_SEED_DEMO_DATA` | `false` | 启动时是否写入演示数据 |
| `MUC_QA_DEFAULT_PAGE_SIZE` | `20` | 列表默认每页数量 |
| `MUC_QA_MAX_PAGE_SIZE` | `100` | 每页数量上限，超过返回 422 |
| `MUC_QA_HOST` / `MUC_QA_PORT` / `MUC_QA_RELOAD` | `127.0.0.1` / `8000` / `false` | `python run.py` 的启动参数 |

生成一个安全的密钥：

```powershell
python -c "import secrets;print(secrets.token_urlsafe(48))"
```

> `.env` 已被 `.gitignore` 忽略，不会提交到 GitHub，可以放心填本地配置。

## 9. 运行测试

测试使用标准库 `unittest`，**不需要安装 pytest**：

```powershell
cd backend
python -m unittest discover -s tests -t . -v      # 全部测试
python -m unittest tests.test_core_api -v         # 只跑某一组
```

测试分两类：

| 文件 | 内容 | 是否需要 socket |
| --- | --- | --- |
| `tests/test_security_and_tokens.py` | 密码哈希、强度校验、JWT 签名 / 过期 / 篡改 | 否 |
| `tests/test_core_api.py` | 冒烟：注册登录、问题回答、点赞收藏、采纳、筛选排序分页（真实 SQLite） | 否 |
| `tests/test_api_contract.py` | 接口契约：OpenAPI 生成、鉴权声明、请求模型校验、错误结构 | 否 |
| `tests/test_sql_dialect.py` | 方言适配：SQL 翻译、PostgreSQL 建表语句、连接串解析（不需要真实数据库） | 否 |
| `tests/test_postgres_live.py` | PostgreSQL 真库集成（默认跳过，需设置 `MUC_QA_TEST_POSTGRES_URL`） | **是** |
| `tests/test_health.py` | 健康检查、文档页、错误格式、CORS 预检 | **是** |
| `tests/test_auth.py` | 注册 / 登录 / 令牌 / 个人资料的 HTTP 行为 | **是** |
| `tests/test_api_flows.py` | 端到端业务流程（问题、回答、点赞收藏、采纳、搜索） | **是** |

带「需要 socket」的三个文件默认通过**进程内 ASGI** 收发请求（不占端口、不发真实网络包）。
想验证真实 `uvicorn` + HTTP 时：

```powershell
$env:MUC_QA_TEST_TRANSPORT="http"    # cmd: set MUC_QA_TEST_TRANSPORT=http
python -m unittest tests.test_api_flows -v
```

测试用数据库写在 `backend/.test-tmp/`（已被 `.gitignore` 忽略），运行结束自动清理。

想验证 PostgreSQL 版本（**会清空目标库的数据，务必用专用测试库**）：

```powershell
$env:MUC_QA_TEST_POSTGRES_URL = "postgresql://muc_qa:密码@localhost:5432/muc_qa_test"
python -m unittest tests.test_postgres_live -v
```

## 10. 数据库说明

### 10.1 默认：SQLite

单文件数据库，位置 `backend/data/muc_qa.db`，首次启动自动建表并写入 9 个预置分类，
无需任何手工操作。表结构变更通过 `app/db/migrations.py` 里的**版本化迁移**管理
（`schema_migrations` 表记录版本），启动时自动执行，重复执行安全。

### 10.2 可选：PostgreSQL

把环境变量改成 PostgreSQL 连接串即可：

```ini
MUC_QA_DATABASE_URL=postgresql://muc_qa:密码@localhost:5432/muc_qa
```

并安装驱动：

```powershell
pip install -r requirements-postgres.txt
```

* 业务层、接口层、测试都不需要改；
* SQL 方言（占位符、去重插入、大小写不敏感查询、自增主键）由
  `app/db/dialects.py` 在运行期自动处理；
* PostgreSQL 使用单独的建表语句（自增列、`lower()` 唯一索引、循环外键），
  与 SQLite 的迁移版本一一对应；
* `/api/v1/health` 会显示当前使用的是 `sqlite` 还是 `postgres`。

完整的建库、切库、排错与上线检查清单见 **[docs/PostgreSQL.md](docs/PostgreSQL.md)**。

## 11. 接口文档

* 交互式文档：启动后访问 `/docs`（Swagger UI）或 `/redoc`
* 纯文本接口清单（含请求 / 响应示例、错误码表）：[`docs/API.md`](docs/API.md)
* OpenAPI 规范：`/openapi.json`，可直接导入 Postman、Apifox、Apifox 插件生成前端 SDK

统一约定：

* 基础地址 `http://127.0.0.1:8000`，接口前缀 `/api/v1`
* 认证头 `Authorization: Bearer <access_token>`
* 错误格式统一为 `{"error": {"code": "...", "message": "...", "details": ...}}`
* 列表统一返回
  `{"items": [...], "total": 137, "page": 1, "page_size": 20, "pages": 7, "has_prev": false, "has_next": true}`

## 12. 如何更新到 GitHub 仓库

本包的全部文件都放在 `backend/` 目录下，文件名都是新建的，因此**不会覆盖**仓库里
已有的任何文件（例如你已有的前端目录、README、`requirements.txt` 等）。
推荐先开一个分支再合并，方便回退：

**第 1 步：在本地仓库切出新分支**

```powershell
cd <你的仓库目录>            # 例如 MUC_QA
git checkout -b backend/fastapi-v1
```

**第 2 步：复制 backend 目录**

把本包解压得到的 `backend` 整个文件夹复制到仓库根目录。如果仓库里**已经存在**
`backend/` 目录，请按下面两种方式之一处理：

* 仓库里的 `backend/` 是空的或只有零散文件：直接把本包的文件复制进去，同名的
  `README.md`、`.gitignore` 会被替换（这是唯一可能覆盖的地方，可先备份）。
* 仓库里已有自己写的后端代码：不要覆盖，改为把本包放到 `backend_new/`，
  逐个文件对比后再合并。

复制完成后检查一下有哪些改动：

```powershell
git status
```

**第 3 步：提交**

```powershell
git add backend
git commit -m "feat(backend): 新增 FastAPI 后端（注册登录、问答、点赞收藏、采纳回答、搜索）"
git push -u origin backend/fastapi-v1
```

**第 4 步：合并**

打开 GitHub 仓库页面，会出现 `Compare & pull request` 提示，点进去填写说明后
`Create pull request`，检查无误再 `Merge pull request`。

**如果只想直接推到主分支**（小项目常见做法）：

```powershell
git add backend
git commit -m "feat(backend): 新增 FastAPI 后端"
git push origin main
```

**用 PyCharm 的图形界面**：`Git` 工具窗口 → 右键待提交文件 → `Add` → 写提交信息 →
`Commit and Push`；推送时在弹窗里选择 `New branch` 即可创建分支。

> `backend/.gitignore` 已经忽略了 `.env`、`data/*.db`、`__pycache__/`、`.test-tmp/`，
> 所以本地配置与数据库文件不会被误提交。

**后续修改代码的流程**：切回该分支（或新开分支）→ 改代码 → `git add` → `git commit`
→ `git push`。如果是新分支，再重复「Compare & pull request」合并即可。

## 13. 常见问题

**Q：启动报 `ModuleNotFoundError: No module named 'app'`**
A：工作目录不对。请确保在 `backend/` 目录下执行 `python run.py`，或在 PyCharm 里把
`backend` 设为 Sources Root。

**Q：`ModuleNotFoundError: No module named 'fastapi'`**
A：依赖没装或虚拟环境没激活。执行 `pip install -r requirements.txt`，
并确认 PyCharm 解释器选的是同一个虚拟环境。

**Q：端口 8000 被占用**
A：`MUC_QA_PORT=8001` 改端口，或 `netstat -ano | findstr :8000` 找到占用进程后结束它。

**Q：前端请求报 CORS 错误**
A：把前端的地址（含端口）加到 `.env` 的 `MUC_QA_CORS_ORIGINS` 里，逗号分隔；
本机任意端口默认已由 `MUC_QA_CORS_ORIGIN_REGEX` 放行。改完需重启服务。

**Q：登录后调用接口仍返回 401**
A：检查请求头是否为 `Authorization: Bearer <token>`（Bearer 后有空格），
以及令牌是否已过期（默认 7 天）。

**Q：改了密码，旧令牌还能用吗？**
A：能。令牌是无状态的（JWT），修改密码不会让已签发令牌立即失效。
课程项目场景不做黑名单；如需强失效可以给用户加 `token_version` 并写进令牌载荷。

**Q：数据库文件在哪？想清空数据重来？**
A：`backend/data/muc_qa.db`。停掉服务后删除该文件（以及同目录的 `-wal` / `-shm`），
下次启动会自动重建表结构并写入预置分类。

**Q：为什么不用 SQLAlchemy / PyJWT / bcrypt？**
A：为了把依赖压到最少（只留 FastAPI 相关 3 个包），降低装不上依赖的风险；
同时标准库实现（scrypt、HMAC-SHA256、sqlite3）都经过充分验证，
代码里也留了替换点，将来想换成 ORM 或 PyJWT 只需改 `app/db/` 与 `app/core/tokens.py`。
