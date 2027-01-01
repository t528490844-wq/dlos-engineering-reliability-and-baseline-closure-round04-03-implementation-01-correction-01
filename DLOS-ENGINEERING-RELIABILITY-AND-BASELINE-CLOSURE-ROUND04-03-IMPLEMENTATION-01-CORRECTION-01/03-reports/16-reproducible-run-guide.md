# 16 · 可复现运行指南

环境：Windows，Python 3.13（`3.13.14 (main, Jun 11 2026, 04:04:46) [MSC v.1944 64 bit (AMD64)]`），工作目录 `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01`；正式目录 `E:\Jarvis` 只读基线；测试根使用 `E:\DLOS-CORR01-*` 前缀并在测试结束后精确清理。

## 1. 运行顺序（均使用 `python -X utf8`）

```powershell
# 工作区根目录
cd "C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01"

# WP01 纯预检与全入口顺序（58 项）
python -X utf8 02-tests/test_wp01_preflight_order.py

# WP02 写入阻断测试（20 项；仅操作专用可销毁对象 + 正式对象非破坏探测）
python -X utf8 02-tests/test_wp02_write_block.py
python -X utf8 02-tests/wp02_route_eval.py

# WP03 负面测试与故障注入（31 项）
python -X utf8 02-tests/test_wp03_negative.py

# WP04 AUTH-01 保持性 + 限定综合回归（9 + 6 项）
python -X utf8 02-tests/test_wp04_auth01_regression.py

# WP04 完整门禁（需独立复制测试根；约 80 秒）
$env:JARVIS_TEST_ROOT='E:\DLOS-IMPL01-CORR01-GATE-TEST'
$env:JARVIS_DEPS='E:\0\pydeps'
$env:JARVIS_GATE_IDENTITY_OUT="C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01\05-evidence\wp04-gate-identity.json"
python -X utf8 01-remediation\.uishot\gate_on_verify.py

# 回滚演练（代码隔离副本 + ACL 回滚/重施加）
python -X utf8 04-rollback/drill_rollback.py

# 独立复现（复制冻结输入到 E:\DLOS-CORR01-REPRO，独立进程重跑 WP01+WP02）
python -X utf8 02-tests/run_independent_reproduction.py

# 正式目录全量终验（1,511 文件 SHA-256）
python -X utf8 02-tests/verify_formal_final.py
```

## 2. 预期结果

- WP01：`WP01: 58/58 PASS all_ok=True`
- WP02：`WP02 write-block: 20/20 PASS, formal 4/4 blocked, all_ok=True`
- WP03：`WP03: 31/31 PASS, formal_unchanged=True, all_ok=True`
- WP04：`WP04 AUTH-01: 9/9, regression: 6/6, formal_unchanged=True, all_ok=True`；门禁 `通过 14 / 14`
- 回滚：`code_drill=True mismatch_drill=True acl_drill=True all_ok=True`
- 独立复现：`repro wp01=True wp02=True all_ok=True`
- 终验：`formal files identical=True count=1511 bytes=9465126632 ... all_ok=True`

## 3. 注意

- 运行 WP02 前确认 `E:\DLOS-IMPL01-CORR01-GATE-TEST` 存在（独立复制测试根）；若缺失需先按 `05-evidence/wp02-test-root-copy.json` 重新独立复制（禁止硬链接）。
- 测试会临时使用 `E:\DLOS-CORR01-*` 目录并在结束时精确清理；不会写入 `E:\Jarvis` 文件字节。
- 若需回滚正式 ACL：`python -X utf8 04-rollback/rollback_acl.py`；重新施加：`python -X utf8 04-rollback/apply_acl.py`。
- 归档包解压复验：见 `05-evidence/archive-verification.json` 与 `07-archive/`。
