# 04 · AUTH-07 实施报告：测试环境数据与运行目录隔离

- 授权：Owner 批准 AUTH-07（本轮最高优先级，实施顺序第一）
- 结论：**PASS**
- 测试：`02-tests/test_auth07_isolation.py` 17/17 PASS；结果 `evidence/auth07-test-results.json`
- 修改文件：`jarvis/isolation.py`（新增）、`jarvis/config.py`、`jarvis/entry.py`、`app.py`、`launch.pyw`、`.uishot/gate_on_verify.py`（后两者同时承载其他授权项改动）

## 一、运行时路径来源梳理

| 路径 | 整改前来源 | 问题 |
|---|---|---|
| `root` | `config.toml [paths] root`（`E:/Jarvis`） | 测试副本若未覆盖 root，`browser-profile`/`logs`/`cache`/`outputs` 仍落正式根 |
| `data` | `[paths] data_dir` 或 `root/data`；`--data-dir` 仅覆盖 `cfg.paths.data` | 仅覆盖数据目录，不覆盖 root 派生的其他可写目录 |
| `models` / `runtime` / `deps` | `[paths] *_dir` 或 `root/*` | 测试副本可能读写正式模型/运行时目录 |
| `browser-profile` | `jarvis/entry.py:231` 原 `cfg.paths.root / "browser-profile"` | 与 `--data-dir` 无关，测试副本共享正式浏览器 Profile |
| `logs` | `launch.pyw` 日志写 `ROOT/logs/app.log` | 测试启动器污染副本/源目录日志 |
| `audit` | `data_dir / "audit.jsonl"`（`jarvis/server/app.py`） | 数据目录未隔离时会写正式审计 |
| 球进程（desktop ball） | `spawn_ball(port, root)` | 测试模式仍指向仓库 root |

## 二、优先级设计（整改后）

显式测试根的激活来源（按优先级）：

1. `--test-root <dir>`（`app.py:36`，透传至 `jarvis/entry.py:run(test_root=...)`）
2. 环境变量 `JARVIS_TEST_ROOT`
3. 配置文件 `[isolation] test_root`
4. 以上均为空 → 生产模式（行为不变）

数据目录：显式 `--data-dir` / `data_dir` 参数优先于 `test_root/data`，但**必须**位于测试根内，否则拒绝启动。

## 三、实现要点

### 1. `jarvis/isolation.py`（新增，88 行）

- `PROD_ROOT = E:\Jarvis`（`resolve()` 后固定）。
- `normalize(value)`：`expandvars` + `expanduser` → `Path.resolve(strict=False)`，消解 `..`、相对路径、大小写差异、符号链接/目录联接（对已存在前缀）。
- `is_within(child, parent)`：规范化后 `c == p or c.is_relative_to(p)`。
- `effective_test_root(test_root, config_test_root)`：按优先级返回规范化测试根；未激活返回 `None`。
- `enforce_isolation(paths, ...)`：
  - 生产模式（`tr is None`）：返回 `mode=production`、`boundary_check=NOT_APPLICABLE_PRODUCTION_MODE`，不改变行为。
  - 测试模式：检查测试根不得等于/包含/被包含于 `E:\Jarvis`；检查 `writable_paths()` 全部 10 项与显式数据目录均位于测试根内；任何违规 → `boundary_check=REJECTED` 并抛 `IsolationError`，**在创建任何目录之前**。

### 2. `jarvis/config.py`

- `Paths`（`config.py:26`）新增 `logs`、`browser_profile`、`cache`、`outputs`、`audit`，`__post_init__` 以 `root` 和 `data` 派生默认值。
- `writable_paths()`（`:62`）返回 10 项：`root`、`data`、`models`、`runtime`、`deps`、`logs`、`browser_profile`、`cache`、`outputs`、`audit`。
- `ensure_all()`（`:81`）：测试模式创建全部可写目录及 `audit` 父目录（审计文件本身不预建）。
- `load(root_dir, *, test_root=None, data_dir=None)`（`:163`）：
  - 测试模式：`Paths.resolve(tr)`，全部子目录来自测试根；若显式 `data_dir` 则覆盖 `data`（仍受边界检查）。
  - 生产模式：保持原 `root` + 逐项覆盖逻辑与 `paths.ensure()`。
  - 在 `ensure*` 之前调用 `enforce_isolation`；写入环境变量 `JARVIS_ISOLATION_MODE` 与 `JARVIS_ISOLATION_REPORT_JSON`。
  - `require_auth` 等原有配置语义未改。

### 3. `jarvis/entry.py`

- `run()` 新增 `test_root: str = ""`；`load_config(root, test_root=test_root, data_dir=data_dir)`；删除原 `if data_dir: cfg.paths.data = ...` 的绕过路径。
- 启动打印 `隔离模式` 与 `运行根`（便于日志验收）。
- `profile = cfg.paths.browser_profile`（`:231`）；测试模式 `ball_root = cfg.paths.root`（`:241`），生产模式仍为 `root`。
- 端口、WebSocket 契约、页面入口未改。

### 4. `app.py` / `launch.pyw` / `.uishot/gate_on_verify.py`

- `app.py`：新增 `--test-root`，透传 `test_root=args.test_root`。
- `launch.pyw`：`_log_stream()` 在 `JARVIS_TEST_ROOT` 存在时日志写 `<test_root>/logs/app.log`；启动子进程参数追加 `--test-root <tr>`。
- `.uishot/gate_on_verify.py`：临时目录优先建在 `<JARVIS_TEST_ROOT>/tmp`；`load_config(tmp, test_root=test_root, data_dir=tmp/"data")` 使每次运行的数据目录唯一且位于测试根内；无测试根时保持原 `tmp/data` 行为。

## 四、必须验证场景与结果（I-01～I-17）

| 用例 | 场景 | 结果 |
|---|---|---|
| I-01 | 默认生产模式路径不变（root=`E:\Jarvis`，data/models/runtime/deps/logs/browser_profile/cache/outputs/audit 全部与基线一致，`mode=production`） | PASS |
| I-02 | 显式测试根：10 项可写路径全部位于测试根内，`browser_profile=<tr>\browser-profile` | PASS |
| I-03 | 显式测试数据目录（根内 `custom-data`）：data 覆盖，其余仍在测试根内 | PASS |
| I-04 | `JARVIS_TEST_ROOT` 环境变量激活 | PASS |
| I-05 | 相对路径 + `..` 规范化到测试根内：允许且解析结果正确 | PASS |
| I-06 | 测试根 = `E:\Jarvis` → `IsolationError` 拒绝 | PASS |
| I-07 | 测试根 = `E:\Jarvis\data\escape`（位于正式根内）→ 拒绝 | PASS |
| I-08 | 显式数据目录 = `E:\Jarvis\data`（测试根外）→ 拒绝 | PASS |
| I-09 | 输入 `E:\Jarvis\data\..`（`..` 落正式根）→ 拒绝 | PASS |
| I-10 | 相对 `..` 越界到桌面 `escape-data` → 拒绝 | PASS |
| I-11 | 等价路径 `E:\JARVIS/./data`（大小写 + `.`）→ 拒绝 | PASS |
| I-12 | `[isolation] test_root = "E:/Jarvis"` 配置误指正式根 → 拒绝 | PASS |
| I-13 | 缺失配置文件 + 显式测试根：不回退正式根 | PASS |
| I-14 | 测试目录不存在：自动创建于测试根内（`created=true`） | PASS |
| I-15 | 真实启动/退出（`--port 49196 --no-browser --no-model --test-root <live-startup>`）：`/api/auth/status` 200、`POST /api/shutdown` 200、退出码 0、`<live-startup>/data/audit.jsonl` 1,454 B | PASS |
| I-16 | 环境变量启动（端口 49202）：可达、退出码 0 | PASS |
| I-17 | 全部测试后正式目录零漂移；`audit.jsonl` SHA 前后均为 `8f196894…a970` | PASS |

补充：越界拒绝测试中曾用真实符号链接 `os.symlink(E:\Jarvis\data, link)` 验证拒绝成功，随后清理该单一测试符号链接，改以等价路径/`..` 用例保留在自动化套件中（避免测试自身留下链接）。规范化函数 `Path.resolve(strict=False)` 对符号链接/联接按解析后真实路径判定。

## 五、验收证据

- `evidence/auth07-test-results.json`：17/17，`all_ok=true`；含 `resolved_path_inventory`（10 项解析路径，`mode=test`）、`formal_directory_drift`（三个目录 added/removed/changed 均为空）、`historical_audit_sha_unchanged=true`、`test_root_written_files_count=21` 及完整 21 文件清单。
- 解析路径清单示例（I-02，测试根 `...\02-tests\test-root-auth07\explicit-root`）：root/data/models/runtime/deps/logs/browser_profile/cache/outputs 全部为该根下子目录，audit 为 `data\audit.jsonl`。
- 真实启动日志：`02-tests/auth07-live-startup.log`（含 `隔离模式 : test`、`运行根 : ...\live-startup`、`数据目录 : ...\live-startup\data`、`模型目录 : ...\live-startup\models`）。
- 历史审计保护：`02-tests/auth07-historical-audit-protection.json` 记录 `audit_sha256_before = 8f196894…a970`、`audit_bytes_before = 94,507`、`startup_features_line_count = 89`；此前正式数据目录曾被追加的 3 条启动审计记录仍原样保留，未清理、未掩盖。
- 测试根写入清单：21 个文件（`live-startup/` 与 `live-env-startup/` 下 `data/audit.jsonl`、`audit.key`、`idempotency.db*`、`lessons.db`、`memory.db`、`tasks.db*`，以及 `bad-config/config.toml`），全部位于测试根内。

## 六、边界与未覆盖项

- 测试根内允许使用硬链接/共享只读模型（如 `E:\DLOS-IMPL01-GATE-TEST\models` 为正式模型只读硬链接，`runtime/*.log` 为空副本），这是测试环境准备，不属于产品路径隔离缺陷；产品代码在测试模式下不会写正式 `runtime`。
- 隔离边界针对"测试模式"；生产模式不施加限制（避免改变正式运行行为），生产目录保护依赖测试模式显式激活与验收证据。
- 未验证并发多测试副本同时运行同一测试根的互斥（不在本授权范围）。
