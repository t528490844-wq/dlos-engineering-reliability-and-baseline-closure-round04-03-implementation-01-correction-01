# 18 · 变更清单

对比基准：冻结输入 `00-input-frozen/IMPLEMENTATION-01/01-remediation` vs 当前 `01-remediation`（排除 `.git` 元数据与 `__pycache__`/`*.pyc` 字节码；详见 `04-rollback/change-manifest.json`）。
统计：modified=9，added=0，deleted=0。

| 变更 | 文件 | 前字节 | 前 SHA-256 | 后字节 | 后 SHA-256 |
|---|---|---|---|---|---|
| modified | `.uishot/gate_on_verify.py` | 21085 | `cb50e59b2120fb31…` | 23736 | `85713b835953a340…` |
| modified | `core_main.py` | 2143 | `a5cb9d0e8034c85b…` | 2290 | `54da9661268c5fb0…` |
| modified | `inference_main.py` | 4724 | `9dfe58a03f7b5b60…` | 5202 | `f3e9d7ee07c442d8…` |
| modified | `jarvis/cli.py` | 11747 | `c3790513717cb391…` | 12544 | `3fce2b68c248d9ea…` |
| modified | `jarvis/config.py` | 10203 | `3f9ba558d2c816a0…` | 11602 | `0769bb3f7310a730…` |
| modified | `jarvis/entry.py` | 11617 | `aa268788dd45078c…` | 11884 | `66f0a1f6c65dcf24…` |
| modified | `jarvis/isolation.py` | 3592 | `da94d3d688dd2a42…` | 25777 | `96187093f321fbd8…` |
| modified | `jarvis/supervisor.py` | 16263 | `30a3f3422638c613…` | 17691 | `c216d04dad6e0fd9…` |
| modified | `launch.pyw` | 5952 | `35ac6c65144b4849…` | 8419 | `ca3718022c696937…` |

## 与 Git HEAD 的关系（`05-evidence/remediation-git-state-final.json`）

- 相对 Git HEAD `e0171d8`：tracked 修改 8 个：`app.py`、`core_main.py`、`inference_main.py`、`jarvis/cli.py`、`jarvis/config.py`、`jarvis/entry.py`、`jarvis/supervisor.py`、`launch.pyw`；untracked 1 个：`jarvis/isolation.py`（相对前置交付是修改而非新增）；ignored/untracked：`.uishot/gate_on_verify.py`。
- `app.py` 相对 Git HEAD 有 IMPLEMENTATION-01 的改动，但相对前置交付未再变化；`jarvis/isolation.py` 与 `.uishot/gate_on_verify.py` 相对前置交付有修改。
- 未提交、未打 tag、未合并主分支、未部署。

## 各文件变更摘要

| 文件 | 变更理由 |
|---|---|
| `jarvis/isolation.py` | 纯预检 `pure_preflight`、边界/语法/重解析点拒绝、只读权限探测、特权剥离、`DirectoryGuard` 目录固定与身份复核、`remove_isolated_tree` 精确清理、`validate_output_path` |
| `launch.pyw` | P0-A：预检先于日志初始化；保留单实例探测与日志功能 |
| `.uishot/gate_on_verify.py` | P0-B：预检先于 tmp/配置创建；身份采集后移；精确清理并释放目录句柄；保持 14 项门禁断言 |
| `jarvis/config.py` | 拆分 `plan_config`（纯规划）与 `load`（先预检后初始化），测试模式路径全部来自测试根 |
| `jarvis/entry.py` | `load_config` 后目录身份复核；测试模式 profile/ball_root 指向测试根 |
| `jarvis/supervisor.py` | `--test-root`、测试模式 endpoint/log 路径落入测试根、子进程透传 `--test-root`、`main` 先纯预检 |
| `jarvis/cli.py` | 测试模式在 `build` 前预检并 `initialize_test_paths`，data_dir 指向测试根 |
| `core_main.py` | 新增 `--test-root` 并透传给 `run(...)` |
| `inference_main.py` | 新增 `--test-root`；测试模式 endpoint 文件经 `validate_output_path` 校验；不再直接改写 `cfg.paths.data` |
