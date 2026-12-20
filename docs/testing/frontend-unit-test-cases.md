# 前端单元测试用例

## 1. 测试范围

- 被测对象：`frontend/app.js`
- 测试目标：验证不依赖真实 DOM、网络和后端的纯函数，以及演示模式下的分页、排序逻辑。
- 测试框架：Node.js 内置 `node:test` + `node:assert/strict`
- 测试代码：`frontend/tests/app.unit.test.js`
- 运行环境：Node.js 24.21.0，Windows
- 用例总数：20

## 2. 测试数据

分类测试数据：

```text
course-study  → 课程学习
exam-prep     → 考试复习
```

问题排序测试数据：

| 问题 ID | created_at | updated_at | views_count | 回答数 | 点赞数 | 收藏数 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-01-01 | 2026-01-03 | 10 | 0 | 3 | 0 |
| 2 | 2026-01-02 | 2026-01-02 | 30 | 2 | 0 | 1 |
| 3 | 2026-01-03 | 2026-01-01 | 20 | 1 | 1 | 2 |

## 3. 测试用例明细

| 编号 | 被测函数/模块 | 测试场景 | 输入或操作 | 预期结果 | 实际结果 |
| --- | --- | --- | --- | --- | --- |
| UTC-001 | `esc` | HTML 特殊字符转义 | `<a href="x">&'`、`null` | `<`、`>`、`&`、引号、单引号被转义；`null` 返回空串 | 通过 |
| UTC-002 | `preview` | 去空白与截断 | `'  hello\\r\\nworld  '`、长度 5 | 返回 `hello…`；短文本不截断 | 通过 |
| UTC-003 | `dateText`、`authorName` | 日期与作者显示 | ISO 时间、昵称/用户名/空作者 | `dateText` 取前 10 位；作者优先昵称，其次用户名，最后“匿名” | 通过 |
| UTC-004 | `filterCategoryOptions` | 浏览筛选默认项 | 选中值为空 | 含“全部分类”，且默认选中空值项；含真实分类 | 通过 |
| UTC-005 | `filterCategoryOptions` | 选中分类与转义 | 分类名含 `<b>&"` | 保留真实分类；分类名被 HTML 转义；不全部分类选中 | 通过 |
| UTC-006 | `formCategoryOptions` | 发布表单未选择分类 | 选中值为空 | 不含“全部分类”；显示“请选择分类”占位项；不默认选中真实分类 | 通过 |
| UTC-007 | `formCategoryOptions` | 发布表单选中分类 | `exam-prep`、无效值 `not-a-category` | 有有效值时选中该分类；无效值时回到占位项，不选中任何真实分类 | 通过 |
| UTC-008 | `sortOptions` | 问题排序选项 | `hottest` | 生成 6 个排序选项，`hottest` 被选中 | 通过 |
| UTC-009 | `searchTypeOptions` | 搜索范围选项 | `state.searchType = 'answer'` | 生成 3 个选项，`answer` 被选中，文案为“只看回答” | 通过 |
| UTC-010 | `pagerHtml` | 常规分页 | `page=2,pages=3,total=25` | 上一页/下一页按钮可用；显示“第 2 / 3 页 · 共 25 条” | 通过 |
| UTC-011 | `pagerHtml` | 首页/末页禁用 | `page=1`、`page=3` | 首页上一页禁用；末页下一页禁用 | 通过 |
| UTC-012 | `pagerHtml` | 页码越界处理 | `page=99,pages=3` | 当前页被钳制为第 3 页；下一页禁用 | 通过 |
| UTC-013 | `answerPager` | 回答分页 | `page=2,pages=2,total=12` | 显示“第 2 / 2 页 · 共 12 条回答”；下一页禁用 | 通过 |
| UTC-014 | `parseTags` | 标签解析 | 中英文逗号、`#` 前缀、空项、6 个标签 | 去掉空项和 `#`；最多保留 5 个；空串返回 `[]` | 通过 |
| UTC-015 | `errorMessage` | API 错误详情拼接 | `error.message` 和两条 `details` | 返回“参数错误：标题太短；分类不存在” | 通过 |
| UTC-016 | `errorMessage` | detail 与兜底文案 | `detail` 字符串、空对象 | 返回 detail；没有可用信息时返回“请求失败（HTTP 500）” | 通过 |
| UTC-017 | `demoPage` | 演示模式分页 | 5 条数据、第 2 页、每页 2 条 | 返回第 3、4 条；`pages=3`；`has_prev/has_next` 正确；空列表 `pages=0` | 通过 |
| UTC-018 | `demoSortQuestions` | 时间/回答数/浏览数排序 | 3 条问题 + 回答/点赞/收藏关联 | `newest`、`oldest`、`updated`、`most_answers`、`most_views`、`most_likes` 顺序正确 | 通过 |
| UTC-019 | `demoSortQuestions` | 最热综合分与默认排序 | 同上，`hottest` 和非法 sort | `hottest` 按点赞×5 + 回答×3 + 收藏×2 排序为 `[1,3,2]`；非法 sort 回退到最新 | 通过 |
| UTC-020 | `deviceId` | 设备 ID 生成 | 空 localStorage | 生成 32 位小写十六进制；第二次调用复用同一个值并写入 localStorage | 通过 |

## 4. 覆盖重点

### 4.1 BUG-002 相关

- `UTC-004`、`UTC-005`：浏览筛选保留“全部分类”；
- `UTC-006`、`UTC-007`：发布表单不出现“全部分类”，未选择时使用占位项，无效值不会误选。

### 4.2 排序与分页相关

- `UTC-008`：六种问题排序；
- `UTC-010` 到 `UTC-013`：问题/回答分页按钮和边界状态；
- `UTC-018`、`UTC-019`：演示模式排序逻辑。

### 4.3 数据解析与安全

- `UTC-001`：HTML 转义，避免分类名等文本注入；
- `UTC-014`：标签解析；
- `UTC-015`、`UTC-016`：接口错误展示；
- `UTC-020`：设备 ID 格式和持久化。

## 5. 未覆盖范围

以下内容属于集成测试或端到端测试，不在本次单元测试范围内：

- 真实浏览器 DOM 渲染；
- 点击事件、页面路由和登录弹窗；
- `fetch` 调用及真实后端 API；
- 个人演示模式的完整流程；
- 样式和响应式布局。
