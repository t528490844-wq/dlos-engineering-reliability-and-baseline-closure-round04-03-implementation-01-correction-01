# 04 · P0-A：launch.pyw 隔离检查前写入的根因与修复

## 1. 根因

整改前 `launch.pyw` 在进入 `app.py` 配置加载与 AUTH-07 检查之前，先初始化日志（`mkdir`、打开 `logs/app.log` 追加写入），违反“纯预检先于任何写入”。因此即使测试根非法（正式目录/父目录/重解析点），也会在正式目录产生日志写入或目录创建。

## 2. 修复方案（严格顺序）

`01-remediation/launch.pyw` 的 `main()` 顺序：

1. 读取 `JARVIS_TEST_ROOT` 原始值（仅纯空白视为未设置；保留尾随空格/点等交由纯预检统一拒绝）。
2. `plan_config(ROOT, test_root=...)`：只读 `config.toml` + `pure_preflight()`（不 mkdir、不打开日志、不写审计/配置、不启动线程/子进程）。
3. `report["mode"] == "test" and boundary_check != "PASS"` → `_emit_error()` 仅写 `sys.__stderr__`（headless 无弹窗），返回码 **4**。
4. `initialize_test_paths(paths)`：在测试根内创建可写目录、固定目录句柄、复核身份与重解析点；失败返回 4。
5. 仅在预检 PASS 后 `_log_stream(log_dir)` 打开 `logs/app.log`，写入首行 `[launch] 隔离预检：mode=test boundary=PASS ...`。
6. 服务身份探测：`jarvis` → 唤起窗口（headless 直接返回 0）；`foreign` → 返回 2；`unreachable` → `runpy.run_path(app.py)`（透传 `--test-root`）。

日志功能未被删除，只是被移到预检与目录初始化之后；错误反馈在预检失败时仅走 stderr/MessageBox。

## 3. 实证结果（`05-evidence/wp01-launch-invalid-roots.json`、`wp01-test-results.json`）

- 非法测试根：`E:\Jarvis`、`E:\`、`E:\Jarvis\data`、`E:\Jarvis\..\Jarvis`、`E:\DLOS-CORR01-WP01-GATE-NO `（尾随空格）、`...DOT.`、UNC `\\127.0.0.1\c$\Jarvis`、`E:foo` 等 **8 例全部 rc=4**，输出“隔离预检失败，拒绝启动（未进行任何文件写入）”，未创建目录/日志，正式目录未变。
- 合法测试根：服务正常启动（`/api/auth/status` 200 且身份键匹配），rc=0，日志首行含 `隔离预检：mode=test boundary=PASS`，全部 11 个写入均在测试根内。
- 静态顺序检查（W-11）：`launch_preflight_before_log` 通过：`plan_config(` 行号早于 `log = _log_stream(`。
- 入口级拒绝同时覆盖：`app.py`、`core_main.py`、`inference_main.py`、`jarvis.cli`、`jarvis.supervisor`、`.uishot/gate_on_verify.py`（详见 07 号报告）。
