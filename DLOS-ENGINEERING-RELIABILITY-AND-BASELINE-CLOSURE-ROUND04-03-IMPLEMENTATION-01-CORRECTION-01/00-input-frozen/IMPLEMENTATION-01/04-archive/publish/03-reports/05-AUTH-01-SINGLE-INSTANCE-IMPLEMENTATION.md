# 05 · AUTH-01 实施报告：启动器单实例检测修复

- 授权：Owner 批准 AUTH-01（实施顺序第二，AUTH-07 通过后执行）
- 结论：**PASS**
- 测试：`02-tests/test_auth01_single_instance.py` 10/10 PASS；结果 `evidence/auth01-test-results.json`
- 修改文件：`launch.pyw`（同时承载 AUTH-07 日志隔离改动）

## 一、问题根因（整改前）

- `launch.pyw:52` 通过窗口/HTML 标题字符串 `"<title>Jarvis</title>"` 判断实例是否运行；实际页面 `jarvis/ui/index.html:6` 标题为 `<title>回声 · Digital Life OS</title>`。
- 因此 `_running(8765)` 在服务已运行时仍返回 `False`，重复启动会再次执行 `app.py` 抢同一端口，触发 `WinError 10048`（ROUND04-02 D-01 已实证）。
- 固定端口 `8765` 是单实例检测前提；不得通过修改页面展示名称掩盖检测问题。

## 二、检测对象与标识（整改后）

- 检测端点：`GET http://127.0.0.1:<PORT>/api/auth/status`（公开只读端点，无需会话）。
- 身份判据 `_is_jarvis_status(obj)`：返回 JSON 必须为对象，且包含 Jarvis 特有字段并满足类型：
  - `require_auth: bool`、`unlocked: bool`、`active_sessions: int`、`session_ttl: int`、`policies: list|dict`、`thresholds: dict`。
- 三态探测 `_probe(port)`（`launch.pyw:77`）：
  - `jarvis`：HTTP 200 且结构匹配 → 已在运行；
  - `foreign`：HTTP 非 200（`HTTPError`）、或返回 JSON 结构不匹配、或端口可连接但无有效身份响应 → 端口被非 Jarvis 程序占用；
  - `unreachable`：端口无监听（连接失败）→ 可安全启动。
- 兼容包装 `_running(port) = _probe(port)["status"] == "jarvis"`。
- 检测**完全不依赖** `<title>` 或窗口标题；页面标题任意变化不影响判定。

## 三、启动状态机与返回行为

| 探测结果 | 行为 | 返回码 |
|---|---|---|
| `jarvis` | 记录"已在运行，唤起窗口"；`HEADLESS=1` 时直接返回；否则尝试用 `cfg.paths.browser_profile` 打开 `http://127.0.0.1:8765/` | 0 |
| `foreign` | 写日志并拒绝启动，不运行 `app.py`（不会盲目起第二个服务实例）；`HEADLESS=1` 下不弹模态框 | 2 |
| `unreachable` | 构造 `sys.argv = ["app.py", "--port", "8765"]`；若 `JARVIS_TEST_ROOT` 存在追加 `--test-root <tr>`；`HEADLESS=1` 追加 `--no-browser`；`runpy.run_path(app.py)` 启动服务 | 正常退出 0 / 启动异常 1 |

- 首次启动、重复启动、正常退出（`/api/shutdown`）、异常退出（强杀进程）、实例恢复路径均有明确行为并已实测。
- `PORT = 8765` 未改；未改服务端端口、WebSocket 契约、应用入口（`app.py` 调用方式与 `run_name="__main__"` 不变）；未改页面展示名称。

## 四、修改前后差异（`launch.pyw`）

- 新增 import：`json`、`socket`、`urllib.error`、`urllib.request`。
- 新增 `_JARVIS_IDENTITY_KEYS`、`_is_jarvis_status()`、`_probe()`；`_running()` 改为兼容包装。
- `_log_stream()`：`JARVIS_TEST_ROOT` 存在时日志目录改为 `<test_root>/logs`（AUTH-07）。
- `_fail()`：`HEADLESS=1` 时直接返回，避免自动化环境模态弹窗阻塞。
- `main()`：以三态探测替代标题检测；已在运行时用 `cfg.paths.browser_profile` 打开窗口；`foreign` 返回 2；启动前按 `JARVIS_TEST_ROOT` 追加 `--test-root`。
- 大小：3,017 B → 5,952 B；SHA `135bc0da…4602` → `35ac6c65…687f`；`git diff --numstat` 68/9。
- 完整差异见 `03-reports/08-MODIFIED-FILES-DIFF.patch`。

## 五、验证用例与结果（S-00～S-11）

| 用例 | 场景 | 结果 |
|---|---|---|
| S-00 | 初始端口 8765 未监听 | PASS |
| S-01 | 第一次启动：服务可达、`/api/auth/status` 200、返回 Jarvis 身份键 | PASS |
| S-02 | 已运行时连续三轮重复启动：每轮返回码 0、端口仍开放、状态 200、监听 PID 唯一不变 | PASS |
| S-05 | `_probe(8765)` 返回 `{"status": "jarvis", "detail": "service identity /api/auth/status matched"}` | PASS |
| S-06 | `POST /api/shutdown` 成功，端口关闭 | PASS |
| S-07 | 实例关闭后重新启动正常（进程持续服务，日志 `TIMEOUT` 为预期阻塞） | PASS |
| S-08 | 强杀服务进程（PID 34208）→ 端口关闭 → 重新启动恢复成功 | PASS |
| S-09 | 端口被外来 HTTP 服务占用（返回 `{"hello":"foreign-service"}`）→ 启动器返回码 **2**，日志记录拒绝原因 | PASS |
| S-10 | 外来服务返回完全不同的 `<title>完全不同的页面标题</title>` 但 `/api/auth/status` 为合法 Jarvis 结构 → `_probe` 仍判 `jarvis` | PASS |
| S-11 | 全部测试后正式目录零漂移、`audit.jsonl` SHA 不变 | PASS |

## 六、证据与日志

- `evidence/auth01-test-results.json`：10/10，`all_ok=true`，含 `formal_directory_drift`（三目录空）。
- `02-tests/test-root-auth01/logs/app.log` 关键行：
  - `[launch] 实例探测：unreachable（no listener）`
  - `[launch] 实例探测：jarvis（service identity /api/auth/status matched）`
  - `[launch] 已在运行，唤起窗口`
  - `[launch] 实例探测：foreign（HTTP response lacked Jarvis service identity）`
  - `[launch] 拒绝启动：端口 8765 已被非 Jarvis 程序占用，拒绝盲目启动第二个服务实例。`
- `02-tests/test-root-auth01/logs/launch-run.log`：各轮启动时间与子进程输出。
- 服务端端口与契约差异检查（综合回归 R-06）：`jarvis/entry.py` diff 不含 `websocket`/`/ws`/`8765`/`serve(` 改动；`PORT = 8765` 常量保留。

## 七、边界与风险

- 若端口被"伪装成 Jarvis 身份结构"的恶意服务占用，`_probe` 会判 `jarvis` 并尝试唤起窗口而不启动服务；属于本机端口信任边界，非本轮授权范围。
- 若 Jarvis 服务正在启动中（端口已监听但尚未能返回合法身份），探测可能短暂判 `foreign` 并返回 2；日志会记录原因，等待数秒重试即可，不会产生重复实例。
- 未在非 Windows 环境验证（`ctypes.windll`、桌面球为 Windows 路径）；本轮为同机验证，不宣称跨环境复现。
