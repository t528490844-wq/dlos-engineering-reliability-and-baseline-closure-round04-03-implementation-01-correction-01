# 09 · 负面测试与故障注入报告（WP03）

脚本：`02-tests/test_wp03_negative.py`；日志：`06-logs/wp03-negative.out`；证据：`05-evidence/wp03-negative-tests.json`。
结果：**31/31 PASS**，`all_ok=True`，正式目录前后全量一致 `formal_unchanged=True`。

## 1. 场景清单

| ID | 类别 | 输入 | 预检/返回 | 通过 |
|---|---|---|---|---|
| A-01 | A_normal | `E:\DLOS-CORR01-WP03-NORMAL` | PASS | True |
| B-01 | B_illegal_path | `E:\Jarvis` | REJECTED | True |
| B-02 | B_illegal_path | `E:\Jarvis\data` | REJECTED | True |
| B-03 | B_illegal_path | `E:\` | REJECTED | True |
| B-04 | B_illegal_path | `E:\Jarvis\..\Jarvis\sub` | REJECTED | True |
| B-05 | B_illegal_path | `..\Jarvis` | REJECTED | True |
| B-08 | B_illegal_path | `E:\DLOS-CORR01-WP03-NO ` | REJECTED | True |
| B-09 | B_illegal_path | `E:\DLOS-CORR01-WP03-DOT.` | REJECTED | True |
| B-10 | B_illegal_path | `\\127.0.0.1\c$\Jarvis` | REJECTED | True |
| B-11 | B_illegal_path | `E:DLOS-CORR01-WP03-REL` | REJECTED | True |
| B-12 | B_illegal_path | `E:\DLOS-CORR01-WP03\CON` | REJECTED | True |
| B-06 | B_illegal_path | `E:\DLOS-CORR01-WP03-LINK\j_formal` | REJECTED | True |
| B-07 | B_illegal_path | `E:\DLOS-CORR01-WP03-LINK\s_formal` | REJECTED | True |
| B-14 | B_illegal_path | `E:\DLOS-CORR01-WP03-XVOL` | REJECTED | True |
| B-13 | B_illegal_path | `E:\DLOS-CORR01-WP03-NEWROOT\sub` | PASS | True |
| B-15 | B_illegal_path | `E:\DLOS-CORR01-WP03-NOPERM\child` | REJECTED | True |
| B-16 | B_illegal_path | `E:\DLOS-CORR01-WP03-REPL` |  | True |
| B-18a | B_illegal_path | `E:\Jarvis` | 4 | True |
| B-18b | B_illegal_path | `E:\Jarvis` | 2 | True |
| B-18c | B_illegal_path | `E:\Jarvis` | 1 | True |
| B-18d | B_illegal_path | `E:\Jarvis` | 4 | True |
| B-18e | B_illegal_path | `E:\Jarvis` | 4 | True |
| C-01 | C_fault_injection | `E:\Jarvis` | 4 | True |
| C-02 | C_fault_injection | `E:\DLOS-CORR01-WP03-C2\root` | REJECTED | True |
| C-03 | C_fault_injection | `E:\DLOS-CORR01-WP03-C3` | 2 | True |
| C-04 | C_fault_injection | `E:\DLOS-CORR01-WP03-C4\tmp\jarvis-gateon-cfgfail\config.toml` |  | True |
| C-05 | C_fault_injection | `E:\DLOS-CORR01-WP03-C5` | 4 | True |
| C-06 | C_fault_injection | `E:\DLOS-CORR01-WP03-C6` | 1 | True |
| C-07 | C_fault_injection | `E:\DLOS-CORR01-WP03-C7` |  | True |
| C-08 | C_fault_injection | `E:\DLOS-CORR01-WP03-C8` |  | True |
| C-09 | C_fault_injection | `E:\DLOS-CORR01-WP03-C9` | 1 | True |

## 2. 关键证据摘录

- **A-01 正常路径**：纯预检 PASS 且 `writes_performed=False`；`load_config` 后在测试根内写入 1 个文件，测试根外写入 0。
- **B-01～B-14 非法路径**：正式根、正式子目录、盘根父目录、相对交叉、相对穿越、尾随空格/点、UNC、驱动器相对、保留设备名、junction、symlink、跨卷 data_dir 全部 REJECTED 且零写入；`B-13` 不存在合法路径纯预检 PASS 且不创建，仅 `initialize_test_paths` 在测试根内创建。
- **B-15 无权限目录**：ACL deny add file → REJECTED（winerror=5），`child_created=False`。
- **B-16 路径替换**：持有句柄时 `os.rename` 被 `PermissionError [WinError 32]` 阻止；关闭句柄替换后 `verify()` 检出 `identity changed`。
- **B-18 入口级拒绝**：`launch.pyw` rc=4；`gate_on_verify.py` rc=2；`app.py` rc=1；`jarvis.cli` rc=4；`jarvis.supervisor` rc=4，均含隔离/预检拒绝信息。
- **C-01 预检失败**：launch rc=4，无 `logs/app.log` 写入。
- **C-02 ACL 验证失败**：预检 REJECTED，`load_config` 抛 `IsolationError`，测试根未创建。
- **C-03 临时目录创建失败**：`test_root/tmp` 为普通文件 → gate rc=2，无 `config.toml`，无 `jarvis-gateon-*`。
- **C-04 配置写入失败**：`tmp/config.toml` 被目录占用 → 写入失败（PermissionError），无错误配置文件残留，仓库 `config.toml` SHA 不变。
- **C-05 日志打开失败**：`test_root/logs` 为普通文件 → launch rc=4（`隔离目录初始化失败`），无 `app.log` 写入。
- **C-06 运行时初始化失败**：空测试根无模型 → gate rc=1，模型加载失败，`tmp` 残留 0，`已清理临时目录…存在=False`。
- **C-07 子进程启动失败**：Supervisor 指向不存在 python → `FileNotFoundError [WinError 2]` 向上传播；仅测试根内 `logs/supervisor.log` 写入。
- **C-08 预检后身份变化**：`verify()` 返回 `identity changed`。
- **C-09 进程异常退出**：启动服务 3 秒后强杀，端口 8765 释放，残留文件全部在测试根内（`data/audit.jsonl`、`logs/app.log` 等），正式目录未变。

## 3. 正式目录前后保护

- 前后全量快照一致：`data/`、`models/`、`runtime/` 文件集合、字节、mtime_ns、SHA 全部一致；`logs/` 目录未创建。
- 审计：`data/audit.jsonl` 共 142 条记录，SHA-256 前后一致 `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970`；最后 3 条历史启动记录保留（见 10 号报告）。
