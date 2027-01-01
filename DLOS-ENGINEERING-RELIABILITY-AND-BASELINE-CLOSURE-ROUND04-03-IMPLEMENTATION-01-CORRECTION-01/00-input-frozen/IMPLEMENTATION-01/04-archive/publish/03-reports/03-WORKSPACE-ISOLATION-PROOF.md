# 03 · 独立工作区隔离证明

## 一、四类目录的物理与逻辑边界

| 角色 | 路径 | 本轮权限 | 实测状态 |
|---|---|---|---|
| 开发活跃工作区 | `C:\Users\SHAONVDEMENG\Desktop\Jarvis` | **只读** | HEAD `e0171d8…`，tracked diff 0 B，staged diff 0 B |
| 整改工作区（独立副本） | `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01\01-remediation` | 读写（仅本目录内 6 个文件） | 见下 |
| 正式运行数据根 | `E:\Jarvis` | **禁止写入** | 1,462 文件 / 408,261,559 B 零漂移 |
| 历史冻结交付 | `...\ROUND04-03\`、`...\ROUND04-02\` | **只读** | 未改动；ROUND04-03 ZIP 95,468 B / `4cbbc0c1…` |

## 二、路径隔离关系（来自 `00-baseline/baseline-identity-freeze.json`）

- `same_path = false`
- `remediation_inside_active = false`
- `active_inside_remediation = false`
- `formal_root = E:\Jarvis` 与整改工作区位于不同卷（C: vs E:），无父子包含关系。
- `isolation_proven = true`

整改副本由 `git archive --format=tar HEAD` 解压得到（710 文件，精确 HEAD blob），并复制 `.git` 元数据用于在副本内采集 Git 身份；**未**在源仓库执行任何写操作，**未**在源仓库与副本之间建立符号链接或目录联接。

## 三、改动仅发生在独立副本内

隔离副本内 `git diff --numstat`（内容差异）：

```
3	1	app.py
80	13	jarvis/config.py
8	7	jarvis/entry.py
68	9	launch.pyw
```

- staged diff：空（0 B）。
- 未跟踪（非忽略）：`jarvis/isolation.py`（新增）。
- 忽略但未跟踪：`.uishot/gate_on_verify.py`（门禁脚本位于 `.gitignore` 忽略目录，原件在副本中直接修改）。
- 无其他文件内容变化。

### 关于 `git status --porcelain` 的失真说明（如实披露）

复制 `.git` 后，副本索引中的 stat 缓存来自源路径，导致 `git status --porcelain` 对 158 个**内容未变**文件显示 ` M`；而：

- `git diff --name-only` 仅列出 4 个文件；
- `git diff --quiet -- <未变文件>` 返回 0；
- `git hash-object --path=<未变文件> <未变文件>` 与 `git rev-parse HEAD:<未变文件>` 相同（示例 `ENGINEERING_RULES.md` 均为 `18747873e34881e3e9f6b655d4d6bdefb36c259d`）；
- `git update-index --refresh` 与 `--really-refresh` 均无法消除该 stat 缓存失真（报告 `needs update`，但内容哈希一致）。

因此本包**不以 `git status` 作为修改范围证据**，修改范围以 `git diff --numstat`、`git diff --name-only` 与逐文件 SHA-256 为准；上述失真不影响工作树内容，也不影响源仓库。

## 四、源仓库与正式目录只读复核

| 检查项 | 结果 |
|---|---|
| 源仓库 HEAD | `e0171d8d45b189ed1034cab2a69570ecee786b44`（未变） |
| 源仓库 `git diff` 字节数 | 0 |
| 源仓库 `git diff --cached` 字节数 | 0 |
| 源仓库分支 | `master` |
| 正式 `data/` | 25 文件 / 12,581,797 B，与基线逐文件一致 |
| 正式 `browser-profile/` | 1,416 文件 / 331,096,829 B，与基线逐文件一致 |
| 正式 `runtime/` | 21 文件 / 64,582,933 B，与基线逐文件一致 |
| 正式 `data/audit.jsonl` | 94,507 B / SHA `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970`（未变） |

## 五、打包边界

- 本交付包**不包含** 990 MB 的完整整改副本（其中 `deliver/` 507 MB、`.git` 463 MB）。
- 包内仅包含：6 个改动文件的最终副本（`00-baseline/remediated-final/`）、5 个基线原件（`00-baseline/originals/`）、统一差异补丁（`03-reports/08-MODIFIED-FILES-DIFF.patch`）、测试脚本与原始日志/结果、基线冻结 JSON、报告与清单。
- 复现完整整改副本的方法见 `16-REPRODUCIBLE-RUN-GUIDE.md`（从源仓库 `git archive HEAD` + 应用补丁 + 复制原件门禁脚本）。
