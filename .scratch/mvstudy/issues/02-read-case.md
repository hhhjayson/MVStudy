# 02 — 从目录读 Markdown 和 notebook

**Parent:** [2 号 Spec](../../../docs/task-02-spec.md) · [共享契约与关闭规则](../../../docs/development.md)

**What to build:** 用自制的一版案例给学生提供可操作的列表与详情；只替换课程材料来源，让正式阅读组件从这里开始。

**Blocked by:** None — can start immediately

**Status:** done

- [x] 按分类和关键词筛选，再进入指定版本，显示讲义章节、代码单元、数据与习题。
- [x] 同一 notebook 重开仍按原顺序，活动脚本和单元格保持静态；缺件显示未提供。

---

## 交付记录

**交付方**：2 号成员（`cases` 域）
**交付提交**：`b269422`（分支 `feat/cases-catalog`，已推送至 `hhhjayson/MVStudy`）
**状态变更**：`ready-for-agent` → `done`

### 处理背景

平台侧此前仅有 `identity` 与 `file` 两域，`cases` 域为空。本票需在 12 号票落地前先行建立案例目录的数据结构与读接口，使 7 号评审的参考实现与 5 号 RAG 的材料定位有稳定来源。经核对 `.scratch/mvstudy/issues/12-publish.md` 的 `Blocked by` 指向本票，故三张表由本票建立。

### 已完成内容

1. **数据结构**：新增 `cases`、`case_versions`、`materials` 三表及迁移 `0003_cases_catalog`，`down_revision` 接 `0002_platform_files`。`cases.current_version → case_versions` 为循环外键，以 `use_alter` 与 `DEFERRABLE INITIALLY DEFERRED` 声明，保证版本与材料可在同一事务写入。
2. **访问判定**：全部收敛至 `access.py`，不设第二判定点。`staff` 材料仅教师与维护者可读；匿名主体一律不可读，含 `course` 材料。
3. **内容解析**：`content.py` 提供 Markdown 章节切分与 notebook 静态解析。解析过程不执行任何单元格，`outputs` 在解析阶段即丢弃，仅保留 `has_output` 布尔值。
4. **读取用例**：`catalog.py` 实现列表、详情、单材料三项。详情按 URL 指定版本读取，不跟随 `current_version`，从而保证已发出的链接永远返回其原始版本。
5. **HTTP 接口**：`GET /api/cases`、`GET /api/cases/{case_id}/versions/{version}`、`GET /api/cases/{case_id}/versions/{version}/materials/{material_id}`。
6. **样例数据**：`seed.py` 生成自制案例 `demo-edge` 第 1 版，含讲义、notebook、数据（CSV）、习题（`course`）与教师答案（`staff`）。
7. **前端**：列表页支持关键词、分类、难度筛选并将条件写入 URL；详情页按材料类型分节渲染，讲义与代码单元均以插值与 `<pre>` 输出。

### 验证结果

| 项目 | 命令 | 结果 |
|---|---|---|
| 单元测试 | `pytest backend/mvstudy/domains/cases -q` | 35 passed |
| 集成测试 | `pytest tests/test_cases_catalog.py -q` | 29 passed |
| 全量回归 | `pytest tests/ backend/mvstudy/domains/cases -q` | 106 passed |
| 结构检查 | `python tools/check_layout.py` | 通过 |
| 迁移一致性 | `alembic heads` / `alembic check` | 单一 head `0003_cases_catalog`；无差异 |
| 前端类型 | `vue-tsc --noEmit` | 0 错误 |
| 前端构建 | `npm run build` | 通过 |

验收条目对应关系：

| 验收条目 | 核验方式 | 结论 |
|---|---|---|
| 按分类与关键词筛选 | `q` / `category` / `level` 及其叠加，通配符 `%`、`_` 已转义 | 符合 |
| 进入指定版本，显示章节、代码单元、数据与习题 | 详情返回 4 个章节（级别 `[1,2,2,2]`）、3 个单元格（`index=[1,2,3]`）、数据材料（`format=text`、`text/csv`）、习题全文 | 符合 |
| notebook 重开保持原顺序且静态 | 连续两次请求响应逐字段相同；响应不含 `outputs` | 符合 |
| 缺件显示未提供 | 删除磁盘对象后返回 `available: false` 与原因，非 5xx | 符合 |

### 相关引用

- 契约：[`docs/interfaces.md`](../../../docs/interfaces.md) C1
- 规格：[`docs/task-02-spec.md`](../../../docs/task-02-spec.md)
- 迁移：`migrations/versions/0003_cases_catalog.py`
- 测试：`tests/test_cases_catalog.py`、`backend/mvstudy/domains/cases/test_catalog.py`

### 遗留问题与后续负责人

| 问题 | 影响 | 后续负责人 |
|---|---|---|
| 未新增按材料读取原始字节的接口 | 二进制材料仅返回 `file_id`，下载统一走 `GET /api/files/{file_id}`（按所有者授权） | 1 号与 2 号协同，见 12 号票记录 |
| 前端无自动化测试 | 交互与视觉回归依赖人工点验 | 2 号（补 vitest） |
| 详情响应中 `algorithms` 恒为空数组 | 算法目录尚未接入 | 14 号票负责人 |
