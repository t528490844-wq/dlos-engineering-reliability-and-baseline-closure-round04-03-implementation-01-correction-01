# 03 · 输入基线与身份冻结（WP00）

## 1. 前置交付身份核验

| 项 | 值 |
|---|---|
| 前置交付目录 | `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01` |
| 只读冻结副本 | `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01\00-input-frozen\IMPLEMENTATION-01` |
| ZIP SHA-256 | `1380e6f30e43b30cff55d3269d064f683ba3adebef0e55baf550aa7df8255e98` |
| ZIP 字节数 | 412363 |
| 文件数 | 985 |
| 总字节数 | 1039955432 |
| 核验结果 | zip_sha_ok=True, zip_bytes_ok=True, 文件数/总字节数一致 |

冻结时间（UTC）：2027-01-01T03:22:33Z；冻结副本设置只读属性（`readonly_attribute_set=True`），后续未修改任何字节。

## 2. 工作区隔离

- 整改工作区：`C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01`（`00-input-frozen/` … `07-archive/`）。
- 整改代码副本 `01-remediation/` 自只读冻结副本复制，恢复可写后仅修改 9 个登记文件（见 18 号报告）。
- 未修改：前置交付原始目录、历史冻结包、正式生产目录 `E:\Jarvis` 文件字节、活跃源仓库 `C:\Users\SHAONVDEMENG\Desktop\Jarvis`（HEAD `e0171d8`，tracked diff 0 B）。
- 正式目录全量基线（`formal-root-before.json`）：1511 文件 / 9465126632 B，采集于 2027-01-01T03:23:38Z。

## 3. 整改前 Git 状态（冻结副本）

- HEAD：`e0171d8d45b189ed1034cab2a69570ecee786b44`，分支 `master`（见 `05-evidence/prior-git-state.json`）。
- 整改后终态（`05-evidence/remediation-git-state-final.json`）：HEAD 不变，`git diff --name-only` 为 app.py, core_main.py, inference_main.py, jarvis/cli.py, jarvis/config.py, jarvis/entry.py, jarvis/supervisor.py, launch.pyw；未跟踪（非忽略）文件：jarvis/isolation.py；`.uishot/gate_on_verify.py` 在 git 中为 ignored/untracked，但属于登记变更文件。
- 说明：`git status --porcelain` 因索引 stat 缓存对约 150+ 未改文件显示 ` M`；真实修改范围以 `git diff --name-only/--numstat`、`change-manifest.json` 与逐文件 SHA-256 为准。

## 4. 冻结输入校验

- `00-input-frozen/input-manifest.json`：schema `dlos.corr01.input-manifest.v1`，清单覆盖冻结副本全部文件（含只读属性设置记录）。
- 冻结副本与前置交付逐文件 SHA-256 一致（由 `freeze_input.py` 核验）。
