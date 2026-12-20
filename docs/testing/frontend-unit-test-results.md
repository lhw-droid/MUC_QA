# 前端单元测试结果

## 1. 测试信息

| 项目 | 内容 |
| --- | --- |
| 测试日期 | 2026-12-17 |
| 测试对象 | `frontend/app.js` |
| 测试代码 | `frontend/tests/app.unit.test.js` |
| 测试用例 | `docs/testing/frontend-unit-test-cases.md` |
| 测试框架 | Node.js 内置 `node:test`、`node:assert/strict` |
| Node.js 版本 | v24.21.0 |
| 操作系统 | Windows |
| 用例总数 | 20 |
| 通过 | 20 |
| 失败 | 0 |

## 2. 执行命令

在 `frontend` 目录运行：

```powershell
node tests/app.unit.test.js
```

也可以通过 `package.json` 的脚本运行：

```powershell
npm test
```

## 3. 执行结果

```text
✔ UTC-001 esc 转义 HTML 特殊字符和空值
✔ UTC-002 preview 去除首尾空白并截断
✔ UTC-003 dateText 和 authorName 处理日期与作者
✔ UTC-004 filterCategoryOptions 保留全部分类并支持默认选中
✔ UTC-005 filterCategoryOptions 选中真实分类并转义分类名
✔ UTC-006 formCategoryOptions 不含全部分类，未选择时显示占位项
✔ UTC-007 formCategoryOptions 选中真实分类并拒绝无效值
✔ UTC-008 sortOptions 生成六种排序并标记当前排序
✔ UTC-009 searchTypeOptions 生成三种搜索范围并选中当前范围
✔ UTC-010 pagerHtml 生成上一页、下一页和总数
✔ UTC-011 pagerHtml 首页/末页禁用对应按钮
✔ UTC-012 pagerHtml 对越界页码做钳制
✔ UTC-013 answerPager 显示回答总数并正确处理末页
✔ UTC-014 parseTags 支持中英文逗号、# 前缀和最多 5 个标签
✔ UTC-015 errorMessage 优先取 error.message 并拼接 details
✔ UTC-016 errorMessage 兼容 detail 和兜底文案
✔ UTC-017 demoPage 正确切片并计算分页标志
✔ UTC-018 demoSortQuestions 支持时间、回答数、浏览数排序
✔ UTC-019 demoSortQuestions 支持最热综合分并默认按最新排序
✔ UTC-020 deviceId 生成 32 位十六进制并复用 localStorage 中的值
ℹ tests 20
ℹ suites 0
ℹ pass 20
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 15.9846
```

## 4. 分项结果

| 测试类别 | 用例编号 | 结果 |
| --- | --- | --- |
| 文本与安全 | UTC-001、UTC-002、UTC-003 | 3/3 通过 |
| 分类筛选与发布表单（BUG-002） | UTC-004、UTC-005、UTC-006、UTC-007 | 4/4 通过 |
| 排序与搜索选项 | UTC-008、UTC-009 | 2/2 通过 |
| 分页 | UTC-010 ~ UTC-013 | 4/4 通过 |
| 标签与错误信息 | UTC-014 ~ UTC-016 | 3/3 通过 |
| 演示模式分页与排序 | UTC-017 ~ UTC-019 | 3/3 通过 |
| 设备 ID | UTC-020 | 1/1 通过 |

## 5. 结论

- 20 个前端单元测试全部通过；
- BUG-002 相关的分类筛选、发布表单选项和无效值回退逻辑通过测试；
- 分页边界、标签解析、错误信息、演示模式排序等纯逻辑通过测试；
- 当前测试未覆盖真实浏览器 DOM、点击事件和后端接口调用，这些需要结合页面手工验收或集成测试。

## 6. 测试代码说明

`frontend/tests/app.unit.test.js` 使用 Node 的 `vm` 模块加载 `frontend/app.js` 中“启动”标记之前的内容，避免执行页面的自动初始化，并提供最小化的 `window`、`document`、`localStorage`、`location`、`crypto` 模拟。

测试文件本身不依赖第三方包，只需要 Node.js 18+。
