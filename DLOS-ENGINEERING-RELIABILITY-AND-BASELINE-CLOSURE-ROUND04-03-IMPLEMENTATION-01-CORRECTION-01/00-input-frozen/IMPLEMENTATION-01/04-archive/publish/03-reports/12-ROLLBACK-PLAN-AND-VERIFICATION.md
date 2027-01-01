# 12 · 回滚方案与回滚验证

## 一、回滚原则

- 原始冻结基线（`ROUND04-03` 包、源仓库 `Jarvis`、正式目录 `E:\Jarvis`）保持不变，回滚只在独立整改工作区 `01-remediation/` 内进行。
- 不通过回滚覆盖/删除历史审计证据；不通过删除异常日志让测试重新通过；不把失败状态改写为 PASS。
- 回滚前后记录逐文件 SHA-256 与 `git diff --numstat` / `git diff --cached --numstat` 状态。
- 若 AUTH-07 失败，AUTH-01/AUTH-02 不得继续；若 AUTH-01 或 AUTH-02 失败，仅回滚对应修改，不扩大范围。

## 二、逐项回滚方案

基线原件位于 `00-baseline/originals/`（来自源仓库 `git show HEAD:<rel>` 与原门禁脚本原件）；整改后快照位于 `00-baseline/remediated-final/`。

| 授权项 | 回滚动作 | 涉及文件 |
|---|---|---|
| AUTH-02 | 用原件覆盖门禁脚本 | `.uishot/gate_on_verify.py` ← `originals/.uishot/gate_on_verify.py` |
| AUTH-01 | 用原件覆盖启动器 | `launch.pyw` ← `originals/launch.pyw`（注：同时撤销该文件中的 AUTH-07 日志隔离改动） |
| AUTH-07 | 用原件覆盖 3 个 tracked 文件并删除新增文件 | `jarvis/config.py`、`jarvis/entry.py`、`app.py` ← `originals/...`；删除 `jarvis/isolation.py` |

**文件级耦合说明**：`launch.pyw` 同时承载 AUTH-07 与 AUTH-01 修改，`.uishot/gate_on_verify.py` 同时承载 AUTH-07 与 AUTH-02 修改，因此单授权回滚按文件级恢复（回滚 AUTH-01 会一并撤销 `launch.pyw` 内的 AUTH-07 日志隔离；回滚 AUTH-02 会一并撤销门禁内的 AUTH-07 临时/数据目录隔离）。完整回滚按 **AUTH-02 → AUTH-01 → AUTH-07** 逆序执行可精确回到基线字节。

## 三、回滚命令（在整改工作区内）

```bash
cd "...\ROUND04-03-IMPLEMENTATION-01"
# 逆序完整回滚
cp 00-baseline/originals/.uishot/gate_on_verify.py 01-remediation/.uishot/gate_on_verify.py
cp 00-baseline/originals/launch.pyw 01-remediation/launch.pyw
cp 00-baseline/originals/jarvis/config.py 01-remediation/jarvis/config.py
cp 00-baseline/originals/jarvis/entry.py 01-remediation/jarvis/entry.py
cp 00-baseline/originals/app.py 01-remediation/app.py
rm 01-remediation/jarvis/isolation.py
# 前向恢复（整改后状态）
cp -r 00-baseline/remediated-final/* 01-remediation/
# 验证
git -C 01-remediation diff --numstat
git -C 01-remediation diff --cached --numstat
```

## 四、回滚验证结果（`evidence/rollback-verification.json`）

- 执行顺序：`rollback_AUTH-02` → `rollback_AUTH-01` → `rollback_AUTH-07`；随后前向恢复。
- 回滚前指纹（`before`，当前最终状态）：

| 文件 | 字节 | SHA-256 |
|---|---|---|
| `app.py` | 2,301 | `d20de40135479d62fa20738d4b044d56acab7fe6da97c8615a84b1ed05f4fff5` |
| `jarvis/config.py` | 10,203 | `3f9ba558d2c816a047e8b10b11e6c9f7ff885ca14b9aa8f0b11b1c0be2816c96` |
| `jarvis/entry.py` | 11,617 | `aa268788dd45078c3c2beaa4c8cad4df30cfe3312da0c140e1fdec1d9f6121f5` |
| `launch.pyw` | 5,952 | `35ac6c65144b484902a6414d09d4c531dba7a73e4433af259dcade1dae31687f` |
| `.uishot/gate_on_verify.py` | 21,085 | `cb50e59b2120fb3138fd37bdc4dbd2e60b893ce8a72495c1e5fc06734a5742fc` |
| `jarvis/isolation.py` | 3,592 | `da94d3d688dd2a42b80ca406c977311d3030374425e5de5275c3d2933311be09` |

- 回滚后基线检查（`baseline_restored_exactly`）：
  - `git_diff_empty = true`
  - `git_staged_empty = true`
  - `gate_equals_original = true`（SHA 回到 `6330fcec…f56a`）
  - `isolation_removed = true`
  - `tracked_match_head = true`（`app.py`→`ce53a8b0…`、`config.py`→`6da0e27d…`、`entry.py`→`4d237e52…`、`launch.pyw`→`135bc0da…`）
- 前向恢复：`forward_restore_exact = true`（6 文件指纹与回滚前逐项一致，git 状态一致）。
- `all_ok = true`。
- 时间：回滚脚本在最终版门禁脚本确定后重跑，结果对应当前 6 个最终文件（`generated_utc` 约 `2026-12-31T15:10Z` 之后）。

## 五、未回滚时的状态声明

- 当前整改工作区处于**整改后最终状态**（前向恢复后），未合并主分支、未提交（`git diff --cached` 为空）、未部署。
- 源仓库与正式目录不受回滚操作影响（回滚仅在 `01-remediation/` 内进行）。
