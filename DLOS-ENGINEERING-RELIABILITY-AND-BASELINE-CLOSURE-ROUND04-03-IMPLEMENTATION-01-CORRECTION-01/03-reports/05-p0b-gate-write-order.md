# 05 · P0-B：gate_on_verify.py 预检前创建临时目录/配置的根因与修复

## 1. 根因

整改前 `.uishot/gate_on_verify.py` 在 `load_config()` 与隔离硬检查之前就调用 `tempfile.mkdtemp` 并写入临时 `config.toml`；若 `JARVIS_TEST_ROOT` 非法或未设置，仍会先在默认临时目录产生目录与配置写入。

## 2. 修复方案（`01-remediation/.uishot/gate_on_verify.py`）

1. 未设置 `JARVIS_TEST_ROOT`（或纯空白）：直接打印 `[FAIL] 正式门禁必须在隔离测试根下运行：请设置 JARVIS_TEST_ROOT（预检未执行；未创建任何目录、未写任何配置）`，返回 2，不创建任何目录/配置。
2. `plan_config(ROOT, test_root=test_root)` 纯预检；`boundary_check != "PASS"` 打印违规列表并返回 2（未创建任何目录/配置）。
3. 计算 `tmp_parent = test_root/tmp`、`tmp = tmp_parent/jarvis-gateon-<pid>-<rand>`，并对 `tmp_parent/tmp/tmp/config.toml/tmp/data` 作为 extra_paths 再次 `pure_preflight`；失败返回 2。
4. 预检 PASS 后才 `capture_engineering_identity(ROOT)`（git 读命令可能刷新 `.git` 索引缓存，故不早于预检）。
5. 才 `create_isolated_dir` 创建 `tmp_parent`/`tmp`，再写入临时 `config.toml`（仅把 `[security] require_auth = true`），`load_config(tmp, test_root=..., data_dir=tmp/data)`。
6. 清理 `cleanup()`：仅允许 `tmp` 位于 `tmp_parent` 内且名称以 `jarvis-gateon-` 开头；先 `release_guards()` 释放 `load_config` 固定的目录句柄（否则 `tmp/data` 被句柄占用导致 `RemoveDirectoryW` 失败），再用 `remove_isolated_tree`（Win32 `DeleteFileW/RemoveDirectoryW`，不经回收站）精确删除；打印删除错误与存在状态。`atexit` 同样注册清理。

## 3. 实证结果

- W-06：缺失测试根 / 正式根 / 尾随空格 / 父目录 `E:\` 四例全部 rc=2 且零目录/零配置；正式目录 `tmp` 未创建；`E:\DLOS-CORR01-WP01-GATE-NO` 未创建。
- W-07 / C-06：合法空测试根（无模型）→ 预检 PASS 后创建 tmp，模型加载失败返回 1，`tmp/jarvis-gateon-*` 残留 **0**（`已清理临时目录…存在=False`）。
- 完整门禁（WP04）：在独立复制测试根 14/14 通过，rc=0，临时目录清理存在=False。
- 静态顺序检查（W-11）：`gate_preflight_before_mkdir` 通过：`plan_config(` 行号早于 `create_isolated_dir(`。
