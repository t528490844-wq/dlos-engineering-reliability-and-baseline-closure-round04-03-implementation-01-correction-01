# 10 · 测试日志索引与关键摘录

> 原始日志随包提供（路径相对包根）；本文件只做索引与摘录，不替代原始日志。

## 一、日志文件清单

| 文件 | 大小 | 来源 | 说明 |
|---|---|---|---|
| `02-tests/auth07-live-startup.log` | 1,817 B | I-15 真实启动/退出 | 含 `隔离模式 : test`、`运行根`、`数据目录`、模型目录与退出输出 |
| `02-tests/auth07-live-env-startup.log` | 1,829 B | I-16 环境变量启动 | 同上，由 `JARVIS_TEST_ROOT` 激活 |
| `02-tests/test-root-auth01/logs/app.log` | — | AUTH-01 套件 | 启动器 `_log_stream()` 输出；含 `[launch]` 探测/拒绝/已在运行日志 |
| `02-tests/test-root-auth01/logs/launch-run.log` | — | AUTH-01 套件 | 各轮启动器子进程 stdout/stderr 与时间戳 |
| `02-tests/auth02-gate-run.log` | 4,237 B | AUTH-02 G-08 真实门禁 | 身份头 + 14 条 `[ok]` + `通过 14 / 14` + 收口 + 清理临时目录 |
| `02-tests/integrated-gate-run.log` | 4,310 B | 综合回归 R-05 真实门禁 | 同上（第二次运行，身份头 start 15:12:06Z） |
| `02-tests/integrated-test-root/logs/app.log` | 3,281 B | 综合回归 R-02～R-04 | 首启 `unreachable` → `隔离模式 : test`；三轮 `jarvis` 唤起；关闭后重启再次 `unreachable` |
| `02-tests/integrated-test-root/logs/launch-run.log` | 1,833 B | 综合回归 | 各轮启动器输出 |

> 说明：测试根下 `data/`（`audit.jsonl`、SQLite 文件等）为运行产物，未纳入交付包；其清单见 `evidence/auth07-test-results.json` 的 `test_root_written_files_sample`（21 项）。

## 二、关键摘录

### 1. AUTH-07 真实启动（`auth07-live-startup.log`）

```
  隔离模式 : test
  运行根   : ...\02-tests\test-root-auth07\live-startup
  界面地址 : http://127.0.0.1:49196/
  模型目录 : ...\02-tests\test-root-auth07\live-startup\models  (0 个)
  数据目录 : ...\02-tests\test-root-auth07\live-startup\data
  身份状态 : 未初始化（首次需设置密码）
```

- 启动后 `/api/auth/status` 返回 200，`POST /api/shutdown` 返回 200，进程退出码 0；`live-startup/data/audit.jsonl` 1,454 B（写入测试根，非正式目录）。

### 2. AUTH-01 启动器日志（`test-root-auth01/logs/app.log`）

```
[launch] 实例探测：unreachable（no listener）
  隔离模式 : test
  运行根   : ...\02-tests\test-root-auth01
  界面地址 : http://127.0.0.1:8765/
...
[launch] 实例探测：jarvis（service identity /api/auth/status matched）
[launch] 已在运行，唤起窗口
...
[launch] 实例探测：foreign（HTTP response lacked Jarvis service identity）
[launch] 拒绝启动：端口 8765 已被非 Jarvis 程序占用，拒绝盲目启动第二个服务实例。
详情见 logs\app.log
```

- 三轮重复启动日志连续三次 `jarvis`；外来服务测试记录 `foreign` 且返回码 2。

### 3. AUTH-02 真实门禁（`auth02-gate-run.log`）

```
  隔离配置：E:\DLOS-IMPL01-GATE-TEST\tmp\jarvis-gateon-m7s25nzn\config.toml
  仓库 config.toml 的 require_auth = False（开发期配置，未改动）
  本次验证配置 require_auth = True
  ===== 正式门禁工程身份（测试开始采集，绑定本次执行） =====
  schema: dlos.gate.engineering-identity.v1
  start_time_utc: 2026-12-31T15:09:42Z
  git_head: e0171d8d45b189ed1034cab2a69570ecee786b44
  branch: master
  workspace_clean: False
  tracked_diff_status: dirty(4 lines)
  staged_diff_status: clean
  untracked_file_count: 1
  untracked_sample: ["jarvis/isolation.py"]
  untracked_ignored_count: 1
  untracked_ignored_sample: [".uishot/gate_on_verify.py"]
  version_string: 0.35.8
  nearest_tag: v0.35.8
  nearest_tag_commit: 6be35dc0552ed5daf01a59b7eec2023b00fc3d7f
  tag_equals_head: False
  head_commits_ahead_of_tag: 5
  code_snapshot: files=145 sha256=e188546a6714cc50b70cd2c4e62ee210924b1a198ea2c231267bf525193716f8
  ...
  [ok]   01 启动后公开 auth 状态：require_auth=true、未解锁、未建档 ...
  ...
  [ok]   14 正确密码重新解锁 → 新会话可访问 /api/state  新会话 ok，unlocked=True

通过 14 / 14
  身份收口：结束时间 2026-12-31T15:10:15Z，代码快照一致=True
  已清理临时目录：E:\DLOS-IMPL01-GATE-TEST\tmp\jarvis-gateon-m7s25nzn（存在=False）
```

### 4. 综合回归（`integrated-test-root/logs/app.log`）

```
[launch] 实例探测：unreachable（no listener）
  隔离模式 : test
  运行根   : ...\02-tests\integrated-test-root
  数据目录 : ...\02-tests\integrated-test-root\data
[launch] 实例探测：jarvis（service identity /api/auth/status matched）
[launch] 已在运行，唤起窗口
...（三轮重复均 jarvis）
[launch] 实例探测：unreachable（no listener）   # 关闭后重启
```

## 三、日志完整性

- 全部日志文件纳入 `SHA256SUMS.txt` 与 `MANIFEST.json` 逐文件哈希登记。
- 失败中间运行（15:08Z 门禁 6/14）日志已被后续运行覆盖，未保留；该事件登记在 `01-EXECUTIVE-SUMMARY.md`、`06-AUTH-02-ENGINEERING-IDENTITY-IMPLEMENTATION.md`、`09-TEST-PLAN-AND-RESULTS.md`、`14-RISKS-AND-OPEN-ISSUES.md`。
