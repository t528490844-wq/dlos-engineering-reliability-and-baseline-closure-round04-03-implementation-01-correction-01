# 09 · 测试计划与结果

## 一、测试环境

| 项 | 值 |
|---|---|
| 操作系统 | Windows（win32） |
| Python | 3.13.14（`C:\Users\SHAONVDEMENG\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe`，`-X utf8`） |
| 依赖目录 | `E:\0\pydeps`（cp313 ABI） |
| 测试工作区 | `...\ROUND04-03-IMPLEMENTATION-01\01-remediation`（独立副本） |
| 门禁测试根 | `E:\DLOS-IMPL01-GATE-TEST\`（`models/Qwen3-8B-Q4_K_M.gguf` 与正式模型只读硬链接 5,027,783,488 B；`runtime/` 硬链接但 `.log` 为空副本；`tmp/` 每次运行 `mkdtemp`） |
| 正式目录 | `E:\Jarvis\{data,browser-profile,runtime}`（全程只读对照） |

## 二、测试套件与结果总表

| 套件 | 脚本 | 用例数 | 通过 | 结果文件 | 生成时间（UTC） |
|---|---|---|---|---|---|
| AUTH-07 隔离 | `02-tests/test_auth07_isolation.py` | 17 | **17** | `evidence/auth07-test-results.json` | 2026-12-31T14:52:12Z |
| AUTH-01 单实例 | `02-tests/test_auth01_single_instance.py` | 10 | **10** | `evidence/auth01-test-results.json` | 2026-12-31T14:59:11Z |
| AUTH-02 身份头 | `02-tests/test_auth02_gate_identity.py` | 10 | **10** | `evidence/auth02-test-results.json` | 2026-12-31T15:05:15Z（最终重跑 15:09–15:10Z） |
| 真实门禁（AUTH-02 G-08） | `.uishot/gate_on_verify.py` | 14 | **14** | `evidence/gate-identity-run.json` + `02-tests/auth02-gate-run.log` | 2026-12-31T15:09:42Z–15:10:15Z |
| 回滚验证 | `02-tests/test_rollback.py` | 1（含 5 项基线检查 + 前向恢复） | **PASS** | `evidence/rollback-verification.json` | 2026-12-31T15:10Z 后（重跑） |
| 综合回归 | `02-tests/test_integrated_regression.py` | 8 | **8** | `evidence/integrated-regression-results.json` | 2026-12-31T15:12Z 左右 |
| 综合回归内真实门禁（R-05） | `.uishot/gate_on_verify.py` | 14 | **14** | `evidence/gate-identity-integrated.json` + `02-tests/integrated-gate-run.log` | 2026-12-31T15:12:06Z–15:12:37Z |
| **合计** | — | **45 项套件用例 + 2 次 14 项门禁 + 回滚** | **全部通过** | — | — |

## 三、执行命令（按任务书顺序）

```bash
cd "C:/Users/SHAONVDEMENG/Desktop/DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01"
python -X utf8 02-tests/test_auth07_isolation.py     # 17/17
python -X utf8 02-tests/test_auth01_single_instance.py  # 10/10
python -X utf8 02-tests/test_auth02_gate_identity.py    # 10/10（内含真实门禁 14/14）
python -X utf8 02-tests/test_rollback.py                # all_ok=true
python -X utf8 02-tests/test_integrated_regression.py   # 8/8（内含真实门禁 14/14）
```

## 四、各套件覆盖矩阵

### AUTH-07（I-01～I-17）
- 生产模式不变（I-01）；显式测试根（I-02/I-04/I-13）；显式数据目录（I-03）；相对路径与 `..`（I-05/I-09/I-10）；等价路径（I-11）；配置误指正式根（I-12）；各类越界拒绝（I-06/I-07/I-08/I-09/I-10/I-11/I-12）；目录自动创建（I-14）；真实启动/退出（I-15/I-16）；正式目录零漂移与审计不变（I-17）。

### AUTH-01（S-00～S-11）
- 初始无监听（S-00）；首启可达（S-01）；三轮重复启动单实例（S-02）；身份探测（S-05）；正常关闭（S-06）；重启（S-07）；强杀恢复（S-08）；外来 HTTP 服务拒绝返回 2（S-09）；标题变化不影响检测（S-10）；正式目录零漂移（S-11）。

### AUTH-02（G-01～G-10）
- 干净仓库（G-01）；脏工作区（G-02）；未跟踪文件（G-03）；整改副本真实身份（G-04）；非 Git 目录 `UNAVAILABLE`（G-05）；快照可复算（G-06）；结束收口不改写开始身份（G-07）；真实门禁 14/14 与身份绑定（G-08）；开发配置未污染（G-09）；正式目录零漂移（G-10）。

### 回滚
- 逆序回滚 AUTH-02 → AUTH-01 → AUTH-07 后：`git_diff_empty=true`、`git_staged_empty=true`、`gate_equals_original=true`、`isolation_removed=true`、`tracked_match_head=true`；前向恢复后 6 文件指纹与 git 状态与回滚前完全一致（`forward_restore_exact=true`）。

### 综合回归（R-01～R-08）
- R-01 正式目录与冻结基线一致；R-02 启动器+隔离首启（监听 PID 唯一、测试根写入、正式零漂移）；R-03 三轮重复启动单 PID 不变；R-04 关闭→重启→关闭；R-05 测试根下真实门禁身份与 14/14；R-06 门禁 14 用例名一致、日志 14 条 `[ok]`、`PORT=8765` 未改、entry diff 不涉 WS/端口、开发配置保留；R-07 改动范围仅 4 tracked + 1 untracked 且与回滚前指纹一致；R-08 全部结束后正式目录与审计 SHA 不变。

## 五、测试中出现的失败与修复（如实记录）

| 时间（UTC） | 现象 | 根因 | 处理 | 结果 |
|---|---|---|---|---|
| 约 15:08 | AUTH-02 重跑门禁 6/14，用例 01 报"新数据目录不应已建档" | 测试模式下门禁 `data` 仍指向共享的 `E:\DLOS-IMPL01-GATE-TEST\data`，上次运行已建档 | 门禁测试模式显式传 `data_dir=tmp/"data"`（每次 `mkdtemp` 唯一） | 15:09 重跑门禁 14/14、套件 10/10 |
| — | 隔离副本 `git status --porcelain` 显示 158 个 ` M` | 复制 `.git` 后索引 stat 缓存失真，内容未变 | 以 `git diff --name-only`/`--numstat` 与 blob 哈希判定修改范围；报告披露 | 实际修改 4 tracked + 1 untracked |

- 上述 15:08 失败日志被 15:09 最终日志覆盖，未保留原始文件；本包不以最终 PASS 掩盖该次失败，已在报告与风险中登记。
- AUTH-07 套件运行于 14:52Z，早于门禁脚本的两次修订；其验证对象为产品隔离代码（`isolation.py`、`config.py`、`entry.py`、`app.py`、`launch.pyw`），这些文件此后未再修改（SHA 与回滚前一致），故 17/17 结果仍对应当前最终代码。

## 六、明确未执行项（不得误读为 PASS）

- AUTH-03 长时稳定性（8 小时 / 3×8 小时周期）：`NOT_EXECUTED`
- 完整产品回归 / 全量 `--all` 测试：`NOT_EXECUTED`（本轮只做限定综合回归）
- AUTH-04 L4 `purge()` 授权链路、AUTH-05 ComfyUI 六项安全修复、AUTH-06 正式认证配置切换、AUTH-08 历史审计链修复：均未在本轮授权范围，状态保持未实施
- 跨机器/跨环境复现：`NOT_VERIFIABLE`（仅同机实测）
