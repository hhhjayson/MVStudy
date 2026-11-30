# 12 — 发布新版本并重开旧版

**Parent:** [2 号 Spec](../../../docs/task-02-spec.md) · [共享契约与关闭规则](../../../docs/development.md)

**What to build:** 案例维护者通过 C2 发布和修订案例；学、师端列表与详情从 C1 读取授权后的快照，教学材料可先独立于算法发布。

**Blocked by:** [02 — 从目录读 Markdown 和 notebook](02-read-case.md)；[11 — 凭文件编号上传和取回受控内容](11-file-store.md)

**Status:** done

- [x] 发布 v2 后列表为 v2、旧链接仍回 v1；同一事务保存版本与材料关系。
- [x] 学生从详情和文件下载两条路径均读不到 staff 答案；教师能定位同版参考文件。

---

## 交付记录

**交付方**：2 号成员（`cases` 域）
**交付提交**：`b269422`（分支 `feat/cases-catalog`，已推送至 `hhhjayson/MVStudy`）
**状态变更**：`ready-for-agent` → `done`

### 处理背景

C1 已具备读取能力，但尚无写入路径，案例内容无法迭代。本票实现 C2 发布与修订，要求版本一经发布即不可变，旧链接始终返回其原始版本。依赖的 11 号票文件接口已可用，文件下载统一经 `GET /api/files/{file_id}` 按所有者授权。

### 已完成内容

1. **发布用例**：`publish.py` 实现 `create_case`（新建案例，版本固定为 1）与 `publish_version`（在既有案例下发布下一版本）。
2. **事务原子性**：版本行、材料行与 `cases.current_version` 指针在同一 `commit` 前写入，异常路径统一回滚。发布不存在"版本已存在但材料缺失"的中间状态。
3. **并发安全**：发布前对案例行加 `SELECT ... FOR UPDATE`，版本号由服务端在锁内计算，避免两个并发请求算出同一版本号而撞主键。
4. **材料独立性**：每版材料以 `{case_id}-v{version}-m{n}` 新建，不复用旧版行，旧版本记录因此保持完整。
5. **请求校验**：`case_id` 限定为 URL 安全标识；材料类型与可见范围按枚举校验；错误码区分 `invalid_params`、`invalid_material`、`unknown_algorithm`。
6. **HTTP 接口**：`POST /api/cases`、`POST /api/cases/{case_id}/versions`。
7. **权限**：维护判定复用 `access.require_case_manager`，教师凭角色即可发布，不依赖 `case.write` 权限码。

### 验证结果

| 验收条目 | 核验方式 | 结论 |
|---|---|---|
| 发布 v2 后列表为 v2 | 发布后 `GET /api/cases` 返回 `version=2` 及新标题 | 符合 |
| 旧链接仍回 v1 | `GET /api/cases/demo-edge/versions/1` 返回原标题与原三份材料 | 符合 |
| 同一事务保存版本与材料关系 | `publish_version` 全函数仅一处 `commit`，位于版本行、材料行与指针写入之后 | 符合 |
| 学生从详情读不到 staff 答案 | 学生详情仅返回 `lecture`、`code`、`exercise` | 符合 |
| 学生从文件下载读不到 staff 答案 | 学生持 `file_id` 请求 `GET /api/files/{file_id}` 返回 404；同一编号教师请求返回 200 | 符合 |
| 教师能定位同版参考文件 | 教师详情返回 `answer` 材料及其 `file_id`，可经文件接口取回 | 符合 |

并发核验：两个线程同时发布同一案例，分别取得 v3 与 v4，无冲突、无重复版本号。

测试与检查：

| 项目 | 结果 |
|---|---|
| `pytest tests/test_cases_catalog.py -q` | 29 passed（C1 14 + C2 15） |
| `pytest tests/ backend/mvstudy/domains/cases -q` | 106 passed |
| `python tools/check_layout.py` | 通过 |

### 相关引用

- 契约：[`docs/interfaces.md`](../../../docs/interfaces.md) C2
- 规格：[`docs/task-02-spec.md`](../../../docs/task-02-spec.md)
- 关联：[02 — 从目录读 Markdown 和 notebook](02-read-case.md)、[11 — 凭文件编号上传和取回受控内容](11-file-store.md)

### 遗留问题与后续负责人

| 问题 | 说明 | 后续负责人 |
|---|---|---|
| 未新增按案例材料读取原始字节的接口 | 本票以"详情不返回 + 单材料接口 404 + 文件接口按所有者拒绝"三路径共同满足验收第 2 条，未在 `cases` 域另开字节读取入口，以避免绕过文件域既有的授权边界。若评审要求提供该接口，建议由 1 号在 `read_bytes` 外层增加材料授权包装，而非在 `cases` 域直接开放 | 1 号（实现）、2 号（接入） |
| 非空 `algorithms` 请求返回 400 `unknown_algorithm` | 算法目录未接入，静默丢弃会使调用方误认为绑定成功，故显式拒绝；接入后放开 | 14 号票负责人 |
| 发布无审计日志 | 当前仅记录创建时间，未记录发布主体 | 2 号（待 15 号票事件机制确定后接入） |
