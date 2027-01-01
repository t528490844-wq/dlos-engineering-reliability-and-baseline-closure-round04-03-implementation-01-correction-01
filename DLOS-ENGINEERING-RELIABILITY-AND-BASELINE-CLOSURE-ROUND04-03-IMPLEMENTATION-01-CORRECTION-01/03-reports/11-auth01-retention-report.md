# 11 · AUTH-01 单实例保持性报告

脚本：`02-tests/test_wp04_auth01_regression.py`；日志：`06-logs/wp04-auth01-run.out`；证据：`05-evidence/wp04-auth01-regression.json`。
结果：**9/9 PASS**。未修改端口（`PORT = 8765`）、WebSocket 契约、后端权限模型或 HTML 标题检测；`launch.pyw` 仍以 `/api/auth/status` 的 Jarvis 特有结构（`require_auth/active_sessions/session_ttl/policies/thresholds/unlocked`）识别服务身份。

## 1. 场景结果

| 场景 | 通过 | 摘要 |
|---|---|---|
| A1-01_first_launch | True | {"pid": 40476, "up": true, "ready_s": 7.92, "http_code": 200, "identity_keys_present": true, "log_has_preflight": true, "log_has_unreachable": true, "launch_port": 8765} |
| A1-02_second_launch_single_instance | True | {"rc": 0, "elapsed_s": 0.25, "first_still_running": true, "log_has_already_running": true, "stdout_tail": []} |
| A1-03_multiple_launch_single_instance | True | {"rc": 0, "elapsed_s": 0.24, "first_still_running": true} |
| A1-04_normal_exit | True | {"shutdown_http": 200, "process_exit_code": 0, "port_closed": true} |
| A1-05_abnormal_exit_and_recovery | True | {"first_up": true, "ready_s": 3.92, "after_kill_port_closed": true, "recovered_up": true, "recovery_ready_s": 3.93} |
| A1-06_foreign_service_json | True | {"dummy": "foreign_json", "rc": 2, "elapsed_s": 0.23, "log_has_reject": true, "log_tail": ["[launch] 实例探测：foreign（HTTP response lacked Jarvis service identity）", "[launch] 拒绝启动：端口 8765 已被非 Jarvis 程序占用，拒绝盲目启动第二个服务实例。", "详 |
| A1-07_identity_endpoint_http500 | True | {"dummy": "http500", "rc": 2, "elapsed_s": 0.22, "log_has_reject": true, "log_tail": ["[launch] 实例探测：foreign（HTTP 500 on /api/auth/status）", "[launch] 拒绝启动：端口 8765 已被非 Jarvis 程序占用，拒绝盲目启动第二个服务实例。", "详情见 logs\\app.log"]} |
| A1-08_service_not_ready_timeout | True | {"dummy": "tcp_not_ready", "rc": 2, "elapsed_s": 1.75, "log_has_reject": true, "log_tail": ["[launch] 实例探测：foreign（port occupied, non-Jarvis or no identity: TimeoutError）", "[launch] 拒绝启动：端口 8765 已被非 Jarvis 程序占用，拒绝盲目启动第二 |
| A1-09_recovery_after_foreign | True | {"up": true, "ready_s": 3.92} |

## 2. 行为说明

- 首次启动：预检 PASS 后初始化测试根并启动服务，`/api/auth/status` 返回 200 且身份键完整（ready 约 7.9 s）。
- 二次/多次启动：探测到 `jarvis` → 日志写“已在运行，唤起窗口”，headless 返回 0（约 0.24 s），不产生第二个服务。
- 正常退出：`POST /api/shutdown` 返回 200，进程退出码 0，端口关闭。
- 异常退出恢复：强杀进程后端口关闭；再次启动成功（ready 约 3.9 s）。
- foreign 服务：返回非 Jarvis JSON → 探测 `foreign`，拒绝启动 rc=2，日志含“非 Jarvis 程序占用”。
- 身份端点异常：HTTP 500 → `foreign（HTTP 500 on /api/auth/status）`，rc=2。
- 服务未就绪：端口可连但无 HTTP 响应 → 1.5 s 超时后判定 `foreign（port occupied, non-Jarvis or no identity: TimeoutError）`，rc=2（约 1.75 s）。
- foreign 后恢复：停止占用后重新启动成功。
- 所有日志/数据库写入均在测试根内，正式目录前后一致。

## 3. 保留风险

- 服务从端口可连到身份端点可响应之间存在就绪窗口；当前探测逻辑先 HTTP 1.5 s 超时，再 TCP 连接判定 `foreign`，不会盲目启动第二个服务，但期间端口若被瞬时占用仍可能误判为 foreign（安全侧拒绝，不产生双实例）。
- 身份伪装：仅依赖公开 `/api/auth/status` 的 JSON 结构特征；恶意本机程序可伪造该结构使启动器误判为已在运行（后果为拒绝启动，不导致越权或双实例）。该风险与 IMPLEMENTATION-01 记录一致，未改变契约。
