# 08 · 修改前后差异

- 完整统一差异补丁：`03-reports/08-MODIFIED-FILES-DIFF.patch`（29,105 B / 672 行，UTF-8 / LF）
- 基线原件：`00-baseline/originals/`
- 整改后文件：`00-baseline/remediated-final/`
- 补丁生成方式：4 个 tracked 文件取隔离副本 `git diff`；`.uishot/gate_on_verify.py` 取原件与整改后 `difflib.unified_diff`；`jarvis/isolation.py` 取空文件到新文件 `unified_diff`。

## 一、差异统计

| 文件 | 增/删行（`--numstat`） | 主要变更 |
|---|---|---|
| `app.py` | +3 / -1 | 新增 `--test-root` 参数并透传给 `run(test_root=...)` |
| `jarvis/config.py` | +80 / -13 | `Paths` 新增 5 个路径字段与 `writable_paths()` / `ensure_all()`；`load()` 增加 `test_root` / `data_dir` 参数、测试模式派生、硬检查调用、环境变量记录 |
| `jarvis/entry.py` | +8 / -7 | `run()` 增 `test_root`；`load_config(root, test_root=..., data_dir=...)`；打印隔离模式与运行根；`profile = cfg.paths.browser_profile`；测试模式球进程根改为 `cfg.paths.root` |
| `launch.pyw` | +68 / -9 | 新增 `_probe()` / `_is_jarvis_status()`；`_running()` 兼容包装；`_fail()` headless 不弹窗；`_log_stream()` 测试根日志；`main()` 三态分流并透传 `--test-root` |
| `jarvis/isolation.py` | 新增 88 行 | `IsolationError`、`normalize()`、`is_within()`、`effective_test_root()`、`enforce_isolation()` |
| `.uishot/gate_on_verify.py` | 原件 328 行 → 484 行（+156 行级别） | 新增 git/快照/身份采集、打印、收口函数；`main()` 开始采集身份、测试根临时目录与独立数据目录；保留旧 `print_run_header()` 不再调用 |

## 二、关键代码差异摘录

### 1. `app.py`

```diff
     ap.add_argument("--data-dir", default="", help="覆盖数据目录（测试/隔离用）")
+    ap.add_argument("--test-root", default="", help="独立测试根目录（激活隔离硬检查）")
...
-               token=args.token, endpoint_file=args.endpoint_file, root=ROOT)
+               token=args.token, endpoint_file=args.endpoint_file, root=ROOT,
+               test_root=args.test_root)
```

### 2. `jarvis/config.py`（核心分支）

```python
tr = effective_test_root(test_root, config_test_root=iso.get("test_root"))
explicit_data = data_dir or pc.get("data_dir")
if tr is not None:
    paths = Paths.resolve(tr)
    if explicit_data:
        paths.data = Path(os.path.expandvars(os.path.expanduser(str(explicit_data))))
else:
    paths = Paths.resolve(pc.get("root", DEFAULT_ROOT))
    ...  # 原逐项覆盖逻辑保持不变
report = enforce_isolation(paths, test_root=tr, data_dir=explicit_data, config_source=p)
os.environ["JARVIS_ISOLATION_MODE"] = report["mode"]
os.environ["JARVIS_ISOLATION_REPORT_JSON"] = json.dumps(report, ensure_ascii=False)
if tr is not None:
    paths.ensure_all()
else:
    paths.ensure()
```

### 3. `jarvis/entry.py`

```diff
-    cfg = load_config(root)
-    if data_dir:
-        cfg.paths.data = Path(data_dir).expanduser()
-        cfg.paths.data.mkdir(parents=True, exist_ok=True)
+    cfg = load_config(root, test_root=test_root, data_dir=data_dir)
+    print(f"  隔离模式 : {os.environ.get('JARVIS_ISOLATION_MODE', 'production')}")
+    print(f"  运行根   : {cfg.paths.root}")
...
-        profile = cfg.paths.root / "browser-profile"
+        profile = cfg.paths.browser_profile
...
-    ball = None if no_browser else spawn_ball(port, root)
+    ball_root = cfg.paths.root if os.environ.get("JARVIS_ISOLATION_MODE") == "test" else root
+    ball = None if no_browser else spawn_ball(port, ball_root)
```

### 4. `launch.pyw`（身份探测核心）

```python
_JARVIS_IDENTITY_KEYS = ("require_auth", "active_sessions", "session_ttl",
                         "policies", "thresholds", "unlocked")

def _is_jarvis_status(obj) -> bool:
    if not isinstance(obj, dict) or not all(k in obj for k in _JARVIS_IDENTITY_KEYS):
        return False
    return (isinstance(obj["require_auth"], bool) and isinstance(obj["unlocked"], bool)
            and isinstance(obj["active_sessions"], int) and isinstance(obj["session_ttl"], int)
            and isinstance(obj["policies"], (list, dict)) and isinstance(obj["thresholds"], dict))

def _probe(port: int) -> dict:
    # GET /api/auth/status
    # 200 + 结构匹配 → jarvis；HTTPError/结构不符/端口可连但无身份 → foreign；无监听 → unreachable
```

`main()` 分流：`jarvis` → 唤起窗口并返回 0；`foreign` → 写日志、拒绝启动、返回 2；`unreachable` → `sys.argv = ["app.py", "--port", "8765"]`（有 `JARVIS_TEST_ROOT` 追加 `--test-root`，`HEADLESS` 追加 `--no-browser`）后 `runpy.run_path(app.py)`。

### 5. `.uishot/gate_on_verify.py`

```python
ident = capture_engineering_identity(ROOT)          # 测试开始时一次性采集
...
tmp = Path(tempfile.mkdtemp(prefix="jarvis-gateon-", dir=str(tmp_parent) if tmp_parent else None))
...
cfg = load_config(tmp, test_root=test_root or None,
                  data_dir=(tmp / "data") if test_root else None)
...
print_identity(ident, iso_cfg=iso_cfg, cfg=cfg, template_cfg=ROOT / "config.toml")
...
snapshot_ok = finalize_identity(ident)              # 只补结束时间与快照一致性
return 0 if (ok == len(results) and snapshot_ok) else 1
```

### 6. `jarvis/isolation.py`（新增，核心边界检查）

```python
PROD_ROOT = Path(r"E:\Jarvis").resolve()
def normalize(value):
    return Path(os.path.expandvars(os.path.expanduser(str(value)))).resolve(strict=False)
def is_within(child, parent):
    c, p = normalize(child), normalize(parent)
    return c == p or c.is_relative_to(p)
def enforce_isolation(paths, *, test_root=None, data_dir=None, config_source=None):
    tr = effective_test_root(test_root)
    ...
    if tr == PROD_ROOT or is_within(tr, PROD_ROOT) or is_within(PROD_ROOT, tr):
        violations.append(...)
    for name, path in resolved.items():
        if not is_within(path, tr):
            violations.append(...)
    if violations:
        report["boundary_check"] = "REJECTED"
        raise IsolationError("隔离边界检查失败，拒绝启动：\n  - " + ...)
    report["boundary_check"] = "PASS"
    return report
```

## 三、未改变项（差异检查）

- `PORT = 8765`：`launch.pyw` 保留。
- `jarvis/entry.py` 差异不涉及 `websocket` / `/ws` / `8765` / `serve(`（综合回归 R-06 自动检查 `false`）。
- `config.toml`：未进入差异集，`require_auth = false` 保留。
- 页面标题与 UI：未进入差异集。
- 14 个门禁 `@case` 名称：原件与整改后完全一致（14/14）。

## 四、复算方法

```bash
# 在整改副本中核对 4 个 tracked 文件差异
git -C 01-remediation diff --numstat
# 对照补丁与最终文件
sha256sum 00-baseline/remediated-final/app.py ...  # 对照 07 清单
```
