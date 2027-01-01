# 01 · 执行摘要（ROUND04-03-IMPLEMENTATION-01）

- 任务：DLOS 工程可靠性与基线闭环 ROUND04-03 第一批有限整改实施
- Owner 授权范围：**仅 AUTH-07、AUTH-01、AUTH-02**
- 执行顺序：AUTH-07 → AUTH-01 → AUTH-02 → 综合回归 → 交付审查（严格按任务书顺序）
- 整改工作区：`C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01\`
- 代码基线：`master @ e0171d8d45b189ed1034cab2a69570ecee786b44`，版本字符串 `0.35.8`，历史 tag `v0.35.8 → 6be35dc0552ed5daf01a59b7eec2023b00fc3d7f`
- 源工作区：`C:\Users\SHAONVDEMENG\Desktop\Jarvis` 全程只读，`tracked/staged diff = 0 B`，HEAD 未变
- 正式数据根：`E:\Jarvis\{data,browser-profile,runtime}` 全程零新增、零删除、零修改

## 一、总体结论

| 项目 | 结论 | 关键证据 |
|---|---|---|
| AUTH-07 测试环境数据与运行目录隔离 | **PASS** | `02-tests/test_auth07_isolation.py` 17/17；越界全部 `IsolationError` 拒绝；正式目录零漂移；`audit.jsonl` SHA 不变 |
| AUTH-01 启动器单实例检测修复 | **PASS** | `02-tests/test_auth01_single_instance.py` 10/10；三轮重复启动均返回 0 且监听 PID 唯一；外来服务返回码 2；标题变化仍判 `jarvis`；强杀后恢复 |
| AUTH-02 正式门禁工程身份头修复 | **PASS** | `02-tests/test_auth02_gate_identity.py` 10/10；真实门禁 14/14、退出码 0；身份头显式记录 HEAD/tag 关系/脏工作区/未跟踪/快照/配置/起止时间 |
| 综合回归（限定范围） | **PASS** | `02-tests/test_integrated_regression.py` 8/8；覆盖三项交互与门禁接口兼容性 |
| 回滚验证 | **PASS** | `evidence/rollback-verification.json` `all_ok=true`；逆序回滚精确回到基线字节，前向恢复精确还原 |
| 正式目录保护 | **PASS** | 1462 文件 / 408,261,559 B 与基线冻结逐文件一致；`audit.jsonl` 94,507 B / SHA `8f196894…a970` 未变 |

**本轮结论：`IMPLEMENTATION-01: PASS`。** 该结论仅表示 AUTH-07、AUTH-01、AUTH-02 三项有限整改按授权范围完成并通过实施级验证；**不代表** AUTH-03/04/05/06/08 已解决，**不代表** Phase 2 整体 PASS，**不授权** 合并回主分支、生产部署、ComfyUI 启用、L4 启用、自学习启用或长稳测试。

## 二、改动范围（共 6 个文件）

| 文件 | 类型 | 大小 | SHA-256 |
|---|---|---|---|
| `app.py` | 修改 | 2,301 B | `d20de40135479d62fa20738d4b044d56acab7fe6da97c8615a84b1ed05f4fff5` |
| `jarvis/config.py` | 修改 | 10,203 B | `3f9ba558d2c816a047e8b10b11e6c9f7ff885ca14b9aa8f0b11b1c0be2816c96` |
| `jarvis/entry.py` | 修改 | 11,617 B | `aa268788dd45078c3c2beaa4c8cad4df30cfe3312da0c140e1fdec1d9f6121f5` |
| `launch.pyw` | 修改 | 5,952 B | `35ac6c65144b484902a6414d09d4c531dba7a73e4433af259dcade1dae31687f` |
| `jarvis/isolation.py` | 新增（untracked） | 3,592 B | `da94d3d688dd2a42b80ca406c977311d3030374425e5de5275c3d2933311be09` |
| `.uishot/gate_on_verify.py` | 修改（ignored-untracked） | 21,085 B | `cb50e59b2120fb3138fd37bdc4dbd2e60b893ce8a72495c1e5fc06734a5742fc` |

- `git diff --numstat`（隔离副本）：`app.py 3/1`、`jarvis/config.py 80/13`、`jarvis/entry.py 8/7`、`launch.pyw 68/9`；staged diff 0 B。
- 未修改 `config.toml`（SHA `b1cddce6…1a2f`，`require_auth = false` 保留）、未修改 `jarvis/ui/*`、未修改 WebSocket 契约、未修改 `PORT = 8765`。

## 三、三项整改要点

1. **AUTH-07**：新增 `jarvis/isolation.py`；`Paths` 统一提供 10 个可写路径（root/data/models/runtime/deps/logs/browser_profile/cache/outputs/audit）；`load()` 在显式测试根（`--test-root` / `JARVIS_TEST_ROOT` / `[isolation] test_root`）激活时，全部可写路径派生自测试根，并在任何 `mkdir`/DB/审计写入之前完成规范化与边界硬检查，越界抛 `IsolationError` 拒绝启动；生产模式行为不变（I-01）。
2. **AUTH-01**：`launch.pyw` 不再依赖页面 `<title>`，改为探测 `GET /api/auth/status` 并校验 Jarvis 特有结构（`require_auth`/`active_sessions`/`session_ttl`/`policies`/`thresholds`/`unlocked`）；区分 `jarvis` / `foreign` / `unreachable` 三态；`foreign` 拒绝启动返回码 2；`HEADLESS` 下不弹模态框；`PORT` 与启动方式未改。
3. **AUTH-02**：`.uishot/gate_on_verify.py` 在测试开始时一次性采集工程身份（HEAD、分支、工作区干净状态、tracked/staged diff、未跟踪文件数量与样本、版本字符串、最近 tag 及指向提交、HEAD 领先 tag 提交数、代码快照摘要、隔离配置与模板配置指纹、起止时间），打印并可选写出 JSON；结束时仅补充结束时间与快照一致性，不重新采集覆盖开始身份；Git 不可用时字段显式标 `UNAVAILABLE`。

## 四、测试与证据总览

- AUTH-07：`evidence/auth07-test-results.json`（17/17，`all_ok=true`）；日志 `02-tests/auth07-live-startup.log`、`auth07-live-env-startup.log`；测试根写入 21 文件。
- AUTH-01：`evidence/auth01-test-results.json`（10/10，`all_ok=true`）；日志 `02-tests/test-root-auth01/logs/app.log`、`launch-run.log`。
- AUTH-02：`evidence/auth02-test-results.json`（10/10，`all_ok=true`）；真实门禁日志 `02-tests/auth02-gate-run.log`（14/14，退出码 0）；身份 JSON `evidence/gate-identity-run.json`。
- 综合回归：`evidence/integrated-regression-results.json`（8/8，`all_ok=true`）；日志 `02-tests/integrated-gate-run.log`（14/14）；身份 JSON `evidence/gate-identity-integrated.json`。
- 回滚：`evidence/rollback-verification.json`（`all_ok=true`）。
- 正式目录：`02-tests/auth07-formal-before.json` 与 `auth07-formal-after.json` 逐文件一致；`02-tests/auth07-historical-audit-protection.json` 记录 `audit.jsonl` 94,507 B / SHA `8f196894…a970`、89 条 `启动/features` 记录。
- 源工作区只读证明：HEAD `e0171d8…`，`git diff` 0 B，`git diff --cached` 0 B。

## 五、实施过程中的真实事件（如实登记）

1. AUTH-02 首次真实门禁运行（15:04Z）通过 14/14 后，为让 `workspace_clean` 同时反映未跟踪文件而修改门禁脚本；重跑（15:08Z）出现 6/14 失败，根因是测试模式下门禁的数据目录仍为共享的 `E:\DLOS-IMPL01-GATE-TEST\data`，上次运行已建档。修复为每次运行显式传入本次 `mkdtemp` 下的 `data_dir=tmp/data`，重跑（15:09Z）恢复 14/14。失败日志被最终日志覆盖，未作为交付证据保留；此处如实披露。
2. 隔离副本复制 `.git` 后 `git status --porcelain` 对 158 个内容未变文件显示 ` M`（索引 stat 缓存失真），而 `git diff --name-only` 仅 4 个文件、`git diff --quiet` 对未变文件返回 0、blob 哈希与 HEAD 一致。本包以 `git diff --numstat`/文件 SHA 作为修改范围依据，不以 `git status` 作为修改证明。
3. 回滚按文件级恢复：`launch.pyw` 同时承载 AUTH-07 与 AUTH-01 修改，`.uishot/gate_on_verify.py` 同时承载 AUTH-07 与 AUTH-02 修改；完整回滚按 AUTH-02 → AUTH-01 → AUTH-07 逆序执行并已实测精确回到基线字节。

## 六、状态与下一步

- 本包为交付即停状态：未合并主分支、未部署、未启用任何未授权能力、未执行长稳测试。
- 等待：GPT 独立复审 → Owner 对下一批授权项（AUTH-03/04/05/06/08 等）逐项裁定。
- 未授权事项保持原状态：AUTH-03 长稳 `NOT_EXECUTED`；AUTH-04 L4 `purge()` 未改；AUTH-05 ComfyUI 六项安全问题未修；AUTH-06 正式认证配置未切换；AUTH-08 历史审计链未修复。
