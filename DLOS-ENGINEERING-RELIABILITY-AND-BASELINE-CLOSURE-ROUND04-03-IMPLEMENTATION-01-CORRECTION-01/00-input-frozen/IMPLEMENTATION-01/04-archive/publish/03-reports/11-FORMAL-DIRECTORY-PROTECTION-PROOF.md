# 11 · 正式目录保护证明

## 一、保护对象

| 目录 | 基线文件数 | 基线总字节 | 收尾文件数 | 收尾总字节 | 漂移（added/removed/changed） |
|---|---|---|---|---|---|
| `E:\Jarvis\data` | 25 | 12,581,797 | 25 | 12,581,797 | 0 / 0 / 0 |
| `E:\Jarvis\browser-profile` | 1,416 | 331,096,829 | 1,416 | 331,096,829 | 0 / 0 / 0 |
| `E:\Jarvis\runtime` | 21 | 64,582,933 | 21 | 64,582,933 | 0 / 0 / 0 |
| **合计** | **1,462** | **408,261,559** | **1,462** | **408,261,559** | **0 / 0 / 0** |

判定口径：逐文件相对路径 + 字节数 + SHA-256 对照 `00-baseline/formal-directories-before.json`；不以 mtime 作为漂移判定。

## 二、逐阶段保护证据

| 阶段 | 证据 | 结果 |
|---|---|---|
| 基线冻结（22:47Z 前） | `00-baseline/formal-directories-before.json` | 初始指纹记录 |
| AUTH-07 套件（14:52Z） | `evidence/auth07-test-results.json`：`formal_directory_drift` 三目录全空、`historical_audit_sha_unchanged=true` | PASS（I-17） |
| AUTH-01 套件（14:59Z） | `evidence/auth01-test-results.json`：`formal_directory_drift` 三目录全空、`audit_unchanged=true` | PASS（S-11） |
| AUTH-02 套件（15:05Z / 重跑 15:10Z） | `evidence/auth02-test-results.json`：`formal_directory_drift` 三目录全空、`audit_unchanged=true` | PASS（G-10） |
| 综合回归（15:12Z） | `evidence/integrated-regression-results.json`：R-01/R-02/R-05/R-08 均与冻结基线逐文件一致、审计 SHA 不变 | PASS |
| 收尾复核 | 三目录 1,462 文件 / 408,261,559 B 与基线一致 | PASS |

套件内快照对照文件：`02-tests/auth07-formal-before.json` 与 `02-tests/auth07-formal-after.json`（各 268,346 B，逐文件记录 bytes + SHA-256）。

## 三、审计文件专项保护

| 字段 | 值 |
|---|---|
| 路径 | `E:\Jarvis\data\audit.jsonl` |
| 大小 | 94,507 B |
| 行数 | 142 |
| SHA-256（基线 / 收尾） | `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970` / 同 |
| `启动/features` 记录数 | 89 |
| 历史追加记录保护 | `02-tests/auth07-historical-audit-protection.json` 记录基线 SHA、字节数、89 条记录样本；此前轮次向正式数据目录追加的 3 条启动审计记录**原样保留**，本轮未清理、未重写、未重签、未删除 |
| 关联文件 | `audit.key` 300 B，SHA `f8114254f9aa4249c2520acdde1797a24f81c90d506ceafec5eb9d3a31bd89e3`（未变） |

## 四、隔离机制如何保证不写正式目录

1. 测试模式（`JARVIS_TEST_ROOT` / `--test-root` / `[isolation] test_root`）下，`Paths.resolve(test_root)` 派生全部 10 个可写路径；`browser-profile`、`logs`、`cache`、`outputs`、`audit` 均不再从 `E:\Jarvis` 派生。
2. `enforce_isolation()` 在 `mkdir`/DB/审计写入之前运行；测试根与正式根有任何交集、或任一可写路径/显式数据目录越界 → 抛 `IsolationError` 拒绝启动（I-06～I-12 实测）。
3. 启动器 `launch.pyw` 日志在测试模式下写 `<test_root>/logs/app.log`；`app.py` 经 `--test-root` 透传，避免启动器拉起生产配置。
4. 门禁脚本 `gate_on_verify.py` 在测试模式下临时目录与数据目录均位于 `<test_root>/tmp/jarvis-gateon-*/` 内，运行结束清理（日志记录 `存在=False`）。
5. 模型与运行时仅以只读硬链接共享于独立测试根 `E:\DLOS-IMPL01-GATE-TEST\`，`runtime/*.log` 为空文件副本，不写正式 `runtime`。

## 五、结论

- 正式目录在本轮全部测试前后 **零新增、零删除、零修改**（1,462 文件逐件一致）。
- 历史三条正式审计记录及整个审计文件未被触碰。
- 该证明来自实际快照对照（`auth07-formal-before/after.json`、各套件结果 JSON、综合回归 R-01/R-08），不是仅凭测试脚本自述。
