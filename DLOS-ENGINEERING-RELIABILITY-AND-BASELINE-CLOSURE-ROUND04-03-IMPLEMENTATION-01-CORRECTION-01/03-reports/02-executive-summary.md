# 02 · 执行摘要

## 1. 任务与判词

任务：`DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01`
目标安全顺序：**冻结输入 → 纯路径预检 → 权限与路径边界验证 → 建立隔离运行环境 → 完成运行时初始化 → 允许写入隔离目录**。

| 工作包 | 验收要点 | 结果 | 关键证据 |
|---|---|---|---|
| WP00 输入冻结与工作区隔离 | 前置交付身份、只读冻结、独立目录、正式目录基线、Git 状态 | **PASS** | `input-manifest.json`、`formal-root-before.json`、`prior-git-state.json` |
| WP01 所有启动入口先预检后写入 | 纯预检零写入、入口统一、路径绕过拒绝、重解析点拒绝、目录固定、正式目录未变 | **PASS**（整改代码范围；58/58） | `wp01-test-results.json`、`wp01-path-matrix.json`、`wp01-entry-inventory.json` |
| WP02 硬链接与共享文件 OS 级写保护 | 文件身份清单、路线评估、实际阻断测试、ACL 继承/局限 | **PASS**（含已披露残余风险） | `wp02-write-block-tests.json`（20/20）、`wp02-route-evaluation.json` |
| WP03 越界拒绝/负面测试/失败恢复 | 非法路径、故障注入、正式目录前后保护、历史审计保留 | **PASS**（31/31） | `wp03-negative-tests.json` |
| WP04 AUTH-01/AUTH-02 保持性与限定综合回归 | 单实例、身份头、5 项交互、不扩大范围 | **PASS**（AUTH-01 9/9，回归 6/6，门禁 14/14） | `wp04-auth01-regression.json`、`wp04-gate-identity.json` |
| WP05 证据链/独立复现/回滚 | 唯一 ID、原始日志、独立复现、回滚演练 | **PASS**（复现等级：同机独立目录） | `independent-reproduction.json`、`rollback-drill.json` |
| WP06 交付包完整性与历史保护 | ZIP/MANIFEST/SHA256SUMS 一致、历史交付与审计未改 | **PASS**（见 `07-archive/` 与 `archive-verification.json`） | `archive-verification.json` |

## 2. 三个 P0 的整改结论

- **P0-A（launch.pyw 隔离检查前写入）**：`launch.pyw` 重排为 `读取参数/环境 → plan_config 纯预检 → boundary_check 判定 → initialize_test_paths → _log_stream 打开日志 → 服务探测/启动 app.py`。预检失败仅 `sys.__stderr__`（+ 可选 MessageBox），不 mkdir、不打开日志。对 `E:\Jarvis`、`E:\`、`E:\Jarvis\data`、`..\Jarvis`、尾随空格/点、UNC、`E:foo` 均返回码 4 且零写入。
- **P0-B（gate_on_verify.py 预检前创建临时目录/配置）**：门禁先 `plan_config` → 对 tmp 路径再次 `pure_preflight` → PASS 后才 `capture_engineering_identity`（避免 git 读刷新 .git 缓存）→ `create_isolated_dir(tmp_parent/tmp)` → 写临时 `config.toml` → `load_config`。失败分支清理改用 `remove_isolated_tree` 并先 `release_guards()` 释放目录固定句柄，残留为 0。
- **P0-C（硬链接不构成只读保护）**：旧测试根 21 个硬链接已消除（经回收站精确清理，正式对象 `nlink` 由 2 降至 1）；新测试根 `E:\DLOS-IMPL01-CORR01-GATE-TEST` 为独立复制（21 文件 / 5,092,365,695 B，SHA 一致，`nlink=1`，无重解析点）；正式 `models`/`runtime` 22 个共享对象叠加 OS 级 ACL Deny 并备份 SDDL。专用对象写入阻断 20/20（覆盖/追加/截断/重命名/删除/替换/硬链接别名/子进程/目录新建子项均被权限层拒绝；控制组移除 ACL 后同一操作立即成功），正式对象探测 4/4 被拒（winerror=5）。

## 3. 关键定量结果

- WP01：58/58；WP02：20/20，正式探测 4/4；WP03：31/31；WP04 AUTH-01：9/9，综合回归：6/6；完整门禁 14/14（`end_snapshot_match=True`，代码快照 145 文件 / `43addf9fa7f5d634…`）。
- 正式目录全量指纹：前 1511 文件 / 9465126632 B，后 1511 文件 / 9465126632 B，changed=0 / added=0 / removed=0。
- 历史审计：`data/audit.jsonl` 共 142 条，SHA-256 `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970` 前后一致；最后 3 条历史启动记录（2026-12-31T21:36:08 / 21:36:14 / 21:37:37，request=启动，action=features）保留。
- 独立复现：同机独立目录 `E:\DLOS-CORR01-REPRO` 独立进程重跑 WP01 + WP02，结果一致，all_ok=True（等级 `same_machine_independent_directory`，不是跨环境）。
- 回滚演练：代码回滚 9/9 恢复至冻结输入哈希；版本不匹配负向测试停止且零修改；ACL 回滚 22/22 恢复 before，再施加 22/22 回到 after，模型写探测仍 winerror=5；all_ok=True。

## 4. 诚实边界与未决事项

1. **未部署**：桌面快捷方式实际指向 `C:\Users\SHAONVDEMENG\Desktop\Jarvis\launch.pyw`（活跃源仓库，未修改）；`E:\Jarvis` 现场仍运行既有代码。按禁令未合并主分支、未部署生产、未提交 commit/tag。**在 Owner 批准部署前，不能宣称现场 AUTH-07 已关闭。**
2. **ACL 局限**：所有者/管理员可改 DACL 绕过（专用对象实测成功）；带 SeBackup/SeRestore 且使用 `FILE_FLAG_BACKUP_SEMANTICS` 的进程可绕过（专用对象实测成功，剥离三项特权后 winerror=5）。正式启动/门禁/测试子进程须先调用 `disable_elevated_file_privileges()`。
3. **残余 TOCTOU**：`DirectoryGuard` 用不带 `FILE_SHARE_DELETE` 的目录句柄阻止重命名/替换，并可在关闭句柄后用 `st_dev+st_ino` 检出替换；句柄仅覆盖进程生命周期，进程退出后释放，仍有理论窗口，已在 WP01 报告披露。
4. **历史归档脚本**：`deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py` 属历史证据归档（非当前产品启动入口），未修改；不得将其作为当前入口执行。
5. **独立复现等级**：同机独立目录/独立进程，非跨机器或跨环境复现。
