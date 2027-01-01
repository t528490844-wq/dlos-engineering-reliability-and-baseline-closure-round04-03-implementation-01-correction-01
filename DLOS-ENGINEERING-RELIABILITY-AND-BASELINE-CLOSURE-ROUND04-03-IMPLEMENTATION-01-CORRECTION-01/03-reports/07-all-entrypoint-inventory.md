# 07 · 全启动入口清单与调用链

扫描范围：`Jarvis.bat`、`run.bat`、桌面快捷方式实际入口、`launch.pyw`、`app.py`、`core_main.py`、`inference_main.py`、`.uishot/gate_on_verify.py`、`jarvis/entry.py`、`jarvis/supervisor.py`、`jarvis/cli.py`、`jarvis/desktop/ball.py`，以及仓库内所有 `load_config(`/`plan_config(`/`Paths.resolve`/`ensure()` 调用点（grep 扫描）。

## 1. 入口清单（行号为源码首次出现位置，详见 `05-evidence/wp01-entry-inventory.json`）

| # | 入口 | 预检行 | 首次写入行 | 可绕过 | 说明 |
|---|---|---|---|---|---|
| 1 | launch.pyw | 135 | 155 | False | 纯预检在任何 _log_stream/mkdir/open 之前；失败仅 stderr/MessageBox |
| 2 | .uishot/gate_on_verify.py | 275 | 307 | False | 纯预检在 tmp 目录创建与临时 config.toml 写入之前；身份采集在预检 PASS 后 |
| 3 | app.py -> jarvis/entry.py | 164 | 128 | False | load_config 内部先纯预检再 initialize_test_paths；spawn_ball/open_window 在其后 |
| 4 | app.py (CLI) | 41 | -1 | False | 仅 argparse 后调用 entry.run；无文件写入 |
| 5 | core_main.py | 45 | -1 | False | 仅 argparse 后调用 entry.run；--test-root 透传 |
| 6 | inference_main.py | 62 | 68 | False | load_config 先预检；endpoint 文件在测试模式校验位于测试根内 |
| 7 | jarvis/supervisor.py | 366 | 379 | False | main 先 plan_config 预检；测试模式 load_config 初始化后才创建 Supervisor/_open_log |
| 8 | jarvis/cli.py (run.bat) | 130 | 137 | False | main 在 build 前纯预检并 initialize_test_paths；AuditLog/Memory 在其后 |
| 9 | jarvis/desktop/ball.py | 500 | 501 | False | open_main 先 load_config（测试模式继承 JARVIS_TEST_ROOT 预检），再 open_window |
| 10 | Jarvis.bat | -1 | -1 | False | 仅调用 python app.py %*，不直接写文件；写入由 app.py/entry 预检 |
| 11 | run.bat | -1 | -1 | False | 仅调用 python -m jarvis.cli；写入由 cli 预检 |

## 2. 桌面快捷方式实际入口（`05-evidence/desktop-shortcut-entry.json`）

- 文件：`C:\Users\SHAONVDEMENG\Desktop\Jarvis.lnk`（2,453 B）。
- 目标可执行：`C:\Users\SHAONVDEMENG\.workbuddy-ai\binaries\python\versions\3.13.12\pythonw.exe`
- 参数（解析）：`C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`；图标 `%USERPROFILE%\Desktop\Jarvis\assets\jarvis.ico`。
- 状态：**未部署**（`deployment_status=NOT_DEPLOYED_PENDING_OWNER_AUTHORIZATION`）。本轮按禁令未修改活跃源仓库 `Desktop\Jarvis`；整改后的等价入口为 `01-remediation/launch.pyw`。在 Owner 批准部署前，现场快捷方式仍执行旧代码，**不能宣称现场 AUTH-07 已关闭**。

## 3. 其他直接调用配置加载的脚本（grep 结果）

- `.uishot/gate_on_verify.py`：已整改（见 05 号报告）。
- `inference_main.py`：`load_config(ROOT, test_root=..., data_dir=...)`，`--test-root` 透传；测试模式 endpoint 文件经 `validate_output_path` 校验位于测试根内。
- `jarvis/cli.py`：先只读 `load_config()`（仅读 config.toml，无写入），测试模式下在 `build()`（创建 AuditLog/Memory/Idempotency/Checkpoint）之前 `plan_config` 预检 + `initialize_test_paths`。
- `jarvis/desktop/ball.py`：`open_main` 先 `load_config`（继承 `JARVIS_TEST_ROOT` 触发预检），再 `open_window`。
- `jarvis/supervisor.py`：`main` 先 `plan_config`，测试模式 PASS 后 `load_config` 初始化，再创建 `Supervisor`（`_open_log` 写 `test_root/logs/supervisor.log`）；子进程参数追加 `--test-root`。
- 历史归档脚本 `deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py`：属历史证据归档，非当前产品入口，未修改；列为残余风险 R-02（不得作为当前入口执行）。

## 4. 入口级拒绝实测（WP01 W-04/W-06/W-08 与 WP03 B-18）

| 入口 | 输入 | 返回码 | 输出含拒绝 | 写入 |
|---|---|---|---|---|
| `launch.pyw` | `E:\Jarvis` | 4 | 隔离预检失败 | 无 |
| `.uishot/gate_on_verify.py` | `E:\Jarvis` / 未设置 | 2 | 隔离预检失败 / 请设置 JARVIS_TEST_ROOT | 无 |
| `app.py --test-root E:\Jarvis` | 正式根 | 1（IsolationError） | 是 | 无 |
| `core_main.py --test-root E:\Jarvis` | 正式根 | 1 | 是 | 无 |
| `inference_main.py --test-root E:\Jarvis` | 正式根 | 1 | 是 | 无 |
| `python -m jarvis.cli`（env 正式根） | 正式根 | 4 | 是 | 无 |
| `python -m jarvis.supervisor`（env 正式根） | 正式根 | 4 | 是 | 无 |
