# 缺陷详情（BUG）

> 状态以 [00-inbox.md](00-inbox.md) 为准；本文件只写背景、复现、验收和证据。

## 模板

```md
## BUG-xxx 标题

- 类型：缺陷
- 状态：待确认
- 优先级：P1 / P2 / P3
- 环境：系统 / 浏览器 / 视口 / commit
- 复现步骤：
  1. ...
  2. ...
- 期望：
- 实际：
- 证据：截图 / 录屏 / 控制台 / 接口返回
- 影响：
- 初步定位：[推测] ...
- 验收标准：
  - [ ] ...
- 关联：文件 / 接口 / 其他 ID
```

---

<a id="bug-001" name="bug-001"></a>

## BUG-001 宽屏下滑时 `.hero-art` 遮挡顶部导航

- 类型：缺陷
- 状态：待确认
- 优先级：P1
- 环境：Edge浏览器，commit 4fb8c92383845e2dba929f9ca9a4121dd913a491
- 复现步骤：
  1. 启动前端，打开 `app.html`
  2. 确保浏览器宽度大于760px，右上角用于美化的图像存在
  3. 观察顶部导航栏右侧的“登录 / 注册”按钮
- 期望：顶部导航完整可见，按钮可点击；hero 区域不与导航重叠
- 实际：`.hero-art` 覆盖顶部导航右侧，按钮被遮挡或无法点击
- 证据：[如图](../assets/BUG-001.png)
- 影响：移动端可能无法打开登录弹窗，直接影响注册 / 登录
- 初步定位：[推测] `.hero-art` 的绝对定位、`z-index` 或父容器 `overflow` 在窄屏下越界；需要检查 `frontend/style.css` 的 `.hero` / `.hero-art` 规则
- 验收标准：
  - [ ] 向下滑动后顶部导航完整可见，登录按钮可点击
  - [ ] `.hero-art` 不超出 hero 区域，不产生横向滚动条
  - [ ] 修复后不出现新的遮挡
- 关联：`frontend/style.css`、`frontend/app.html`

<a id="bug-002" name="bug-002"></a>

## BUG-002 发布问题时，全部分类不应出现在分类选项中

- 类型：缺陷
- 状态：待验收
- 优先级：P2
- 环境：Edge浏览器，commit 4fb8c92383845e2dba929f9ca9a4121dd913a491
- 复现步骤：
  1. 登录后打开“提问”页
  2. 展开“选择分类”下拉框
  3. 第一项显示“全部分类”，且可以被选中并提交
- 期望：发布/编辑问题的分类下拉只显示真实分类（课程学习、选课经验等），默认选中第一个真实分类或“请选择分类”；“全部分类”只用于浏览筛选
- 实际：“全部分类”出现在发布表单中，选中后 `category_slug` 为空，问题被保存为无分类
- 证据：待补修复后截图；相关代码见 `frontend/app.js` 的 `filterCategoryOptions` / `formCategoryOptions` / `renderAsk`
- 影响：问题分类缺失，分类筛选和分类计数不准确
- 初步定位：`frontend/app.js` 的 `categoryOptions()` 同时用于浏览筛选和发布/编辑表单，需要拆成“筛选选项”和“表单选项”两套
- 修复内容：已拆为 `filterCategoryOptions()`（筛选，保留“全部分类”）和 `formCategoryOptions()`（发布/编辑，不含“全部分类”，带“请选择分类”占位）；提问页 `<select>` 加 `required`，提交前校验 `categorySlug`，浏览页筛选保持不变。
- 已知限制：后端 `POST /questions` 仍允许不传 `category_slug`；本 BUG 只约束发布页表单，如果要求接口层也禁止无分类，需要另加后端校验。
- 验收标准：
  - [ ] 发布/编辑问题的分类下拉不出现“全部分类”
  - [ ] 默认真实分类，或显示“请选择分类”并校验必选
  - [ ] 提交后问题的 `category` 正确
  - [ ] 浏览页的分类筛选仍保留“全部分类”
- 关联：REQ-012、`frontend/app.js`

---

<a id="bug-003" name="bug-003"></a>

## BUG-003 使用样例数据库时，从回答第二页切回第一页报错

- 类型：缺陷
- 状态：待确认
- 优先级：P1
- 环境：后端日志显示 Python 3.13 + SQLite；前端为 `app.js` 的回答页渲染逻辑；Edge浏览器
- 复现步骤：
  1. 使用样例数据库，打开一个回答数超过 10 条的问题（例如 `#question/1`）
  2. 在回答区分页到第 2 页
  3. 点击“上一页”回到第 1 页
- 期望：正常显示第 1 页回答，分页可来回切换
- 实际：页面报错；浏览器控制台出现多个 `GET /api/v1/answers/{id}` 的 404 / 500，后端日志出现 `sqlite3.InterfaceError: bad parameter or other API misuse`
- 证据：
  - 浏览器日志：[BUG-003-BROWSER-LOG.txt](../assets/BUG-003/BUG-003-BROWSER-LOG.txt)
  - 后端日志：[BUG-003-BACKEND-LOG.txt](../assets/BUG-003/BUG-003-BACKEND-LOG.txt)
  - 后端日志关键行：`answers.py:29` → `answer_service.get_detail` → `repositories/answers.py:65` → `database.py:142` → `sqlite3.InterfaceError`
- 影响：回答分页不可用，问题详情页可能整体加载失败
- 初步定位：[推测] `renderQuestion` 会对当前页每条回答再请求一次 `/answers/{id}`；切页时并发请求集中发出，部分 ID 已不存在（404），同时 SQLite 连接/线程使用出现 `InterfaceError`（500），最终触发前端错误。需要避免 N+1 请求、对 404 做降级，并检查连接生命周期与线程安全
- 验收标准：
  - [ ] 第 2 页 → 第 1 页可以正常显示，不报错
  - [ ] 反复切页 10 次，控制台无 404/500
  - [ ] 某条回答恰好被删除时，页面能跳过它继续显示其他回答
  - [ ] 后端日志不再出现 `sqlite3.InterfaceError`
- 关联：`frontend/app.js` 的 `renderQuestion`、`backend/app/services/answer_service.py`、`backend/app/repositories/answers.py`、`backend/app/db/database.py`

- 复核记录（2026-12-03）：
  - 本机使用样例数据库，在有 12 条回答的问题中，第 2 页与第 1 页来回切换 10 次，页面未复现报错。
  - 本机 Python 3.14.7 环境运行 `python -m unittest tests.test_core_api -q`，64 项核心测试通过；该测试不能代替浏览器翻页验收。
  - 原报告发生在 Python 3.13 环境，记录了 404、500 和 `sqlite3.InterfaceError`；原因尚未确认，仍需在原环境用最新代码复测。
  - 状态保持“待确认”，暂不勾选尚未验证的验收项。
---

<a id="bug-004" name="bug-004"></a>

## BUG-004 问题详情页没有回答排序按钮

- 类型：缺陷
- 状态：待验收
- 优先级：P2
- 环境：问题详情页；Edge浏览器
- 复现步骤：
  1. 打开任意有多个回答的问题详情
  2. 查看回答区顶部
  3. 找不到任何排序控件
- 期望：提供回答排序按钮或下拉框，例如“最早 / 最新 / 最热”，切换后重新请求并显示对应顺序
- 实际：回答区没有排序入口，只能使用默认 `oldest` 顺序
- 影响：用户无法按最新或最热查看回答；已采纳回答也不一定在显眼位置
- 初步定位：`frontend/app.js` 的 `renderQuestion` 请求 `/questions/{id}/answers` 时没有传 `sort`，页面也没有排序 UI；后端已支持 `sort=oldest/newest/hottest`
- 修复内容：回答区新增“最早 / 最新 / 最热”下拉框；`answerPageForQuestion` 请求带 `sort`；切换排序重置第 1 页并复用当前 `question`，避免重复请求详情导致浏览量增加；演示模式 `demoApi` 的回答列表已支持 `oldest/newest/hottest`。
- 证据：待补修复后截图；相关代码见 `frontend/app.js` 的 `answerPageForQuestion`、`#answerSort` 和 `demoApi` 回答列表
- 验收标准：
  - [ ] 回答区有排序控件
  - [ ] 切换排序后请求带上对应 `sort` 参数
  - [ ] 切换排序时重置到第 1 页
  - [ ] 默认排序行为明确
  - [ ] 分页后保持当前排序
  - [ ] 已采纳回答在“最热”排序下位于第一页第一条（见 FEAT-006）
- 已知限制：`oldest` / `newest` 不会强制把采纳回答置顶；如果要求所有排序都置顶，需要后端 `SORT_EXPRESSIONS` 增加 `a.is_accepted DESC`（FEAT-006）。
- 关联：REQ-017、FEAT-006、`frontend/app.js`

---

<a id="bug-005" name="bug-005"></a>

## BUG-005 个人演示模式与连接后端模式功能不一致

- 类型：缺陷
- 状态：待确认
- 优先级：P2
- 环境：个人演示模式 vs 连接后端模式；Edge浏览器
- 复现步骤：
  1. 打开个人演示模式，查看已有回答，回答下出现“留言 / 追问”入口
  2. 在个人演示模式发布回答，表单出现“来源名称 / 来源链接 / 适用范围 / 信息日期”等可选输入
  3. 切换到连接后端模式，重复上述操作
  4. 连接后端模式没有“留言 / 追问”，发布回答也没有来源字段
- 期望：两种模式的功能和表单一一致
- 实际：演示模式多出留言/追问和来源字段，连接后端模式没有
- 证据：
  - [演示模式](../assets/BUG-005/BUG-005-01.png)
  - [连接后端](../assets/BUG-005/BUG-005-02.png)
- 影响：演示与真实系统行为不一致，容易误导验收和答辩；用户以为后端已支持评论/来源
- 初步定位：演示模式的 mock 逻辑沿用了原型的留言/追问和来源字段，而当前后端 v1 的 `AnswerCreateRequest` 只有 `content`，也没有评论接口；两套渲染分支的字段不一致
- 验收标准：
  - [ ] 明确列出两种模式的功能矩阵
  - [ ] 演示模式独有的功能在界面上标注“仅演示”
  - [ ] 连接后端模式不显示未实现的功能，或后端补齐对应接口
  - [ ] 来源字段按 FEAT-008 的结论统一；评论/追问按 REQ-022 的结论统一
  - [ ] 切换模式后不会出现“功能消失”的误导
- 关联：FEAT-008、Q-001、REQ-022、`frontend/app.js`
