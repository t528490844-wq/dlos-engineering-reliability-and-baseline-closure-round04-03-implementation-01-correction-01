# 13 · 综合回归报告（限定范围）

- 脚本：`02-tests/test_integrated_regression.py`
- 结果：`evidence/integrated-regression-results.json`（8/8，`all_ok=true`）
- 生成时间（UTC）：约 `2026-12-31T15:12Z`（身份头 `15:12:06Z`–`15:12:37Z`）
- 结论：**PASS**

## 一、范围声明

本综合回归**仅**覆盖任务书第六节限定的 5 项：

1. 测试环境隔离（AUTH-07）
2. 启动器单实例（AUTH-01）
3. 工程身份头（AUTH-02）
4. 三项之间的交互
5. 原有正式门禁接口兼容性

**不包含**：完整产品回归、全量 `--all` 测试、8 小时稳定性测试、三个独立长稳周期。本轮回归通过**不能**推断 Renderer 内存增长、ComfyUI 安全、L4 授权、历史审计链等已解决。

## 二、用例与结果

| 用例 | 覆盖点 | 实测结果 | 结论 |
|---|---|---|---|
| R-01 | 综合回归开始前正式目录与冻结基线逐文件一致 | data 25 / browser-profile 1,416 / runtime 21 文件；added/removed/changed 均为空 | PASS |
| R-02 | 启动器 + 隔离交互（首启） | 端口 8765 首启 `unreachable` → 服务可达；`/api/auth/status` 200；监听 PID `32836`（唯一）；测试根 `integrated-test-root` 写入 `data/audit.jsonl`、`data/audit.key`、SQLite 文件等，`browser-profile` 已创建；日志含 `隔离模式 : test` 与测试根路径；正式目录启动期间零漂移 | PASS |
| R-03 | 已运行时三轮重复启动 | 三轮返回码均 0、端口仍开放、监听 PID 始终为 `32836`（单实例且 PID 不变） | PASS |
| R-04 | 关闭 → 重启 → 关闭 | `POST /api/shutdown` 成功、端口关闭、进程退出；重启后端口开放、状态 200、PID `32988`；再次关闭成功、端口关闭 | PASS |
| R-05 | 测试根隔离下真实门禁与身份头 | 门禁退出码 0、日志 `通过 14 / 14`；身份 JSON `gate-identity-integrated.json`：HEAD `e0171d8…`、branch `master`、`workspace_clean=false`、`tracked_diff_status=dirty(4 lines)`、`untracked_file_count=1`（`jarvis/isolation.py`）、version `0.35.8`、nearest tag `v0.35.8` → `6be35dc…`、`tag_equals_head=false`、ahead 5、`require_auth=true`、模板配置 SHA `b1cddce6…1a2f`、隔离配置位于 `E:\DLOS-IMPL01-GATE-TEST\tmp\jarvis-gateon-qr_2a6wq\config.toml`、`end_snapshot_match=true`、快照 `files=145 / e188546a…716f8`；正式目录零漂移 | PASS |
| R-06 | 原正式门禁接口兼容性 | 原件与整改后 `@case` 名称完全一致（14 个）；日志 14 条 `[ok]`；`通过 14 / 14`；`launch.pyw` 保留 `PORT = 8765`；`jarvis/entry.py` diff 不涉 `websocket`/`/ws`/`8765`/`serve(`；开发配置 `require_auth = false` 保留 | PASS |
| R-07 | 改动范围与回滚前状态一致 | `git diff --name-only` = `app.py`、`jarvis/config.py`、`jarvis/entry.py`、`launch.pyw`；staged 空；untracked = `jarvis/isolation.py`；numstat 3/1、80/13、8/7、68/9；6 文件 SHA 与 `rollback-verification.json` 的 `before` 指纹一致 | PASS |
| R-08 | 全部回归结束后正式目录与审计不变 | 三目录与冻结基线一致（0/0/0）；`audit.jsonl` SHA 前后均为 `8f196894…a970` | PASS |

## 三、交互重点结论

- **AUTH-07 × AUTH-01**：`launch.pyw` 在测试模式下把 `--test-root` 透传给 `app.py`，日志写测试根；首启与重复启动均在测试根内运行，正式浏览器 Profile 与数据目录零写入；`foreign` 分支仍能正确拒绝（AUTH-01 套件 S-09）。
- **AUTH-07 × AUTH-02**：门禁在测试模式下每次运行使用 `E:\DLOS-IMPL01-GATE-TEST\tmp\jarvis-gateon-*/` 作为临时目录，并把 `data_dir` 指向该临时目录下 `data/`；身份头 `test_config_identity` 明确记录隔离配置路径与模板配置 SHA，且测试结束临时目录已清理（日志 `存在=False`）。
- **AUTH-01 × AUTH-02**：单实例探测读取 `/api/auth/status`，该端点在 `require_auth=true` 未解锁状态下仍为公开只读（门禁用例 01/02 已验证 200 与未解锁状态），不会因认证门禁开启而破坏单实例识别。
- **三项 × 正式门禁**：14 个门禁用例名称与断言未变，仅在测试前后增加身份采集/收口与隔离数据目录，退出码语义不变（全部通过且快照一致才返回 0）。

## 四、未扩大范围的说明

- 未执行 `tests/` 全量回归与 8 小时/3×8 小时长稳。
- 未对 ComfyUI、L4 `purge()`、正式认证配置、历史审计链做任何修改或验证。
- 本次综合回归为同机验证，不构成跨环境复现证明。
