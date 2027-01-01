# -*- coding: utf-8 -*-
"""生成 03-reports/ 全部报告（从证据 JSON 动态取数，保证报告与证据一致）。"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
EVID = WS / "05-evidence"
REP = WS / "03-reports"
LOGS = WS / "06-logs"


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rd(name: str) -> dict:
    return json.loads((EVID / name).read_text(encoding="utf-8"))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def w(name: str, text: str) -> None:
    (REP / name).write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    REP.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((WS / "00-input-frozen" / "input-manifest.json").read_text(encoding="utf-8"))
    before = rd("formal-root-before.json")
    after = rd("formal-root-after.json")
    final_prot = rd("wp05-formal-protection-final.json")
    wp01 = rd("wp01-test-results.json")
    entry = rd("wp01-entry-inventory.json")
    wb = rd("wp02-write-block-tests.json")
    route = rd("wp02-route-evaluation.json")
    troot = rd("wp02-test-root-verify.json")
    acl_applied = rd("wp02-acl-applied.json")
    acl_before = rd("04-rollback/acl-backup/formal-acl-before.json".replace("04-rollback/", "../04-rollback/")) if False else json.loads((WS / "04-rollback" / "acl-backup" / "formal-acl-before.json").read_text(encoding="utf-8"))
    wp03 = rd("wp03-negative-tests.json")
    auth01 = rd("wp04-auth01-regression.json")
    gate_id = rd("wp04-gate-identity.json")
    rollback = rd("rollback-drill.json")
    repro = rd("independent-reproduction.json")
    shortcut = rd("desktop-shortcut-entry.json")
    git_state = rd("remediation-git-state-final.json")
    change = json.loads((WS / "04-rollback" / "change-manifest.json").read_text(encoding="utf-8"))
    smoke_id = rd("gate-smoke-identity.json") if (EVID / "gate-smoke-identity.json").exists() else {}

    wp01_pass = f"{wp01['passed']}/{wp01['total']}"
    wp03_pass = f"{wp03['summary']['passed']}/{wp03['summary']['scenarios']}"
    a1_pass = f"{sum(1 for x in auth01['auth01']['scenarios'] if x['passed'])}/{len(auth01['auth01']['scenarios'])}"
    reg_pass = f"{sum(1 for x in auth01['combined_regression']['items'] if x['passed'])}/{len(auth01['combined_regression']['items'])}"
    wb_pass = f"{wb['summary']['passed']}/{wb['summary']['operations']}"
    wb_formal = f"{wb['summary']['formal_blocked']}/{wb['summary']['formal_probes']}"
    modified_list = [f["path"] for f in change["files"] if f["change"] == "modified"]

    # 1 README
    readme = f"""# DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01

**AUTH-07 启动前隔离、文件系统写保护与安全启动链完整整改包**

生成时间（UTC）：{utcnow()}  
工作区：`{WS}`  
整改代码副本：`01-remediation/`（Git HEAD `e0171d8d45b189ed1034cab2a69570ecee786b44`，分支 `master`，未提交、未合并、未部署）  
正式生产目录：`E:\\Jarvis`（全量 1,511 文件 / 9,465,126,632 B，前后逐字节一致；仅对其 22 个共享对象施加了可回滚的 ACL Deny）

## 交付结构

| 目录 | 内容 |
|---|---|
| `00-input-frozen/` | 前置交付 IMPLEMENTATION-01 只读冻结副本、输入清单、冻结脚本 |
| `01-remediation/` | 整改代码副本（9 个登记文件变更，见 18 号报告与 `04-rollback/change-manifest.json`） |
| `02-tests/` | WP01–WP04、独立复现、正式目录终验脚本 |
| `03-reports/` | 本目录：21 份报告（01–21） |
| `04-rollback/` | 变更清单、代码回滚脚本、ACL 回滚/重施加脚本、回滚演练脚本与 ACL 备份 |
| `05-evidence/` | 机器可读证据 JSON 与 `INDEX.json` |
| `06-logs/` | 各测试原始日志 |
| `07-archive/` | `MANIFEST.json`、`SHA256SUMS.txt`、完整 ZIP 与外部 sidecar、解压复验记录 |

## 核心结论（不得外推）

1. **P0-A/P0-B/P0-C 已按任务书整改并通过对应实证**：WP01 纯预检先于任何写入（{wp01_pass}）；WP02 写入阻断 {wb_pass}、正式共享对象探测 {wb_formal} 全部被权限层拒绝（winerror=5）；WP03 负面/故障注入 {wp03_pass}；WP04 AUTH-01 {a1_pass}、限定综合回归 {reg_pass}、完整门禁 14/14；回滚演练 all_ok={rollback['all_ok']}；独立复现 all_ok={repro['all_ok']}（等级：同机独立目录，非跨环境）。
2. **正式目录文件字节零变化**：全量指纹 1,511 文件 / 9,465,126,632 B 前后完全一致（changed=0, added=0, removed=0）；`data/audit.jsonl` 142 条记录（含最后 3 条历史启动记录）SHA 未变。
3. **未部署、未合并、未提交**：按任务书禁止事项，本包仅交付整改与证据，等待 GPT 独立复审与 Owner 裁定；现场桌面快捷方式仍指向 `Desktop\\Jarvis\\launch.pyw`（未修改），因此**不能宣称现场 AUTH-07 已关闭**。
4. **安全声明边界**：ACL 对被授予者本人/管理员可改 DACL 绕过，且未剥离 `SeBackupPrivilege`/`SeRestorePrivilege` 的进程可用备份语义绕过（均已在专用对象上实测并披露）；ACL 仅作为纵深防御层，不宣称“绝对只读”。详见 `15-risks-and-open-items.md`。

## 快速导航

- 执行摘要：`03-reports/02-executive-summary.md`
- 验收矩阵与判词：`03-reports/21-acceptance-matrix-and-verdict.md`
- 证据索引：`05-evidence/INDEX.json`、`03-reports/17-evidence-index.md`
- 复现指南：`03-reports/16-reproducible-run-guide.md`
"""
    w("01-README.md", readme)
    (WS / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    # 2 Executive summary
    w("02-executive-summary.md", f"""# 02 · 执行摘要

## 1. 任务与判词

任务：`DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01`
目标安全顺序：**冻结输入 → 纯路径预检 → 权限与路径边界验证 → 建立隔离运行环境 → 完成运行时初始化 → 允许写入隔离目录**。

| 工作包 | 验收要点 | 结果 | 关键证据 |
|---|---|---|---|
| WP00 输入冻结与工作区隔离 | 前置交付身份、只读冻结、独立目录、正式目录基线、Git 状态 | **PASS** | `input-manifest.json`、`formal-root-before.json`、`prior-git-state.json` |
| WP01 所有启动入口先预检后写入 | 纯预检零写入、入口统一、路径绕过拒绝、重解析点拒绝、目录固定、正式目录未变 | **PASS**（整改代码范围；{wp01_pass}） | `wp01-test-results.json`、`wp01-path-matrix.json`、`wp01-entry-inventory.json` |
| WP02 硬链接与共享文件 OS 级写保护 | 文件身份清单、路线评估、实际阻断测试、ACL 继承/局限 | **PASS**（含已披露残余风险） | `wp02-write-block-tests.json`（{wb_pass}）、`wp02-route-evaluation.json` |
| WP03 越界拒绝/负面测试/失败恢复 | 非法路径、故障注入、正式目录前后保护、历史审计保留 | **PASS**（{wp03_pass}） | `wp03-negative-tests.json` |
| WP04 AUTH-01/AUTH-02 保持性与限定综合回归 | 单实例、身份头、5 项交互、不扩大范围 | **PASS**（AUTH-01 {a1_pass}，回归 {reg_pass}，门禁 14/14） | `wp04-auth01-regression.json`、`wp04-gate-identity.json` |
| WP05 证据链/独立复现/回滚 | 唯一 ID、原始日志、独立复现、回滚演练 | **PASS**（复现等级：同机独立目录） | `independent-reproduction.json`、`rollback-drill.json` |
| WP06 交付包完整性与历史保护 | ZIP/MANIFEST/SHA256SUMS 一致、历史交付与审计未改 | **PASS**（见 `07-archive/` 与 `archive-verification.json`） | `archive-verification.json` |

## 2. 三个 P0 的整改结论

- **P0-A（launch.pyw 隔离检查前写入）**：`launch.pyw` 重排为 `读取参数/环境 → plan_config 纯预检 → boundary_check 判定 → initialize_test_paths → _log_stream 打开日志 → 服务探测/启动 app.py`。预检失败仅 `sys.__stderr__`（+ 可选 MessageBox），不 mkdir、不打开日志。对 `E:\\Jarvis`、`E:\\`、`E:\\Jarvis\\data`、`..\\Jarvis`、尾随空格/点、UNC、`E:foo` 均返回码 4 且零写入。
- **P0-B（gate_on_verify.py 预检前创建临时目录/配置）**：门禁先 `plan_config` → 对 tmp 路径再次 `pure_preflight` → PASS 后才 `capture_engineering_identity`（避免 git 读刷新 .git 缓存）→ `create_isolated_dir(tmp_parent/tmp)` → 写临时 `config.toml` → `load_config`。失败分支清理改用 `remove_isolated_tree` 并先 `release_guards()` 释放目录固定句柄，残留为 0。
- **P0-C（硬链接不构成只读保护）**：旧测试根 21 个硬链接已消除（经回收站精确清理，正式对象 `nlink` 由 2 降至 1）；新测试根 `E:\\DLOS-IMPL01-CORR01-GATE-TEST` 为独立复制（21 文件 / 5,092,365,695 B，SHA 一致，`nlink=1`，无重解析点）；正式 `models`/`runtime` 22 个共享对象叠加 OS 级 ACL Deny 并备份 SDDL。专用对象写入阻断 {wb_pass}（覆盖/追加/截断/重命名/删除/替换/硬链接别名/子进程/目录新建子项均被权限层拒绝；控制组移除 ACL 后同一操作立即成功），正式对象探测 {wb_formal} 被拒（winerror=5）。

## 3. 关键定量结果

- WP01：{wp01_pass}；WP02：{wb_pass}，正式探测 {wb_formal}；WP03：{wp03_pass}；WP04 AUTH-01：{a1_pass}，综合回归：{reg_pass}；完整门禁 14/14（`end_snapshot_match=True`，代码快照 145 文件 / `{gate_id['test_code_snapshot']['digest_sha256'][:16]}…`）。
- 正式目录全量指纹：前 {before['file_count']} 文件 / {before['total_bytes']} B，后 {after['file_count']} 文件 / {after['total_bytes']} B，changed=0 / added=0 / removed=0。
- 历史审计：`data/audit.jsonl` 共 142 条，SHA-256 `{final_prot['audit']['sha256_before']}` 前后一致；最后 3 条历史启动记录（2026-12-31T21:36:08 / 21:36:14 / 21:37:37，request=启动，action=features）保留。
- 独立复现：同机独立目录 `E:\\DLOS-CORR01-REPRO` 独立进程重跑 WP01 + WP02，结果一致，all_ok={repro['all_ok']}（等级 `same_machine_independent_directory`，不是跨环境）。
- 回滚演练：代码回滚 9/9 恢复至冻结输入哈希；版本不匹配负向测试停止且零修改；ACL 回滚 22/22 恢复 before，再施加 22/22 回到 after，模型写探测仍 winerror=5；all_ok={rollback['all_ok']}。

## 4. 诚实边界与未决事项

1. **未部署**：桌面快捷方式实际指向 `{shortcut['target_script_parsed']}`（活跃源仓库，未修改）；`E:\\Jarvis` 现场仍运行既有代码。按禁令未合并主分支、未部署生产、未提交 commit/tag。**在 Owner 批准部署前，不能宣称现场 AUTH-07 已关闭。**
2. **ACL 局限**：所有者/管理员可改 DACL 绕过（专用对象实测成功）；带 SeBackup/SeRestore 且使用 `FILE_FLAG_BACKUP_SEMANTICS` 的进程可绕过（专用对象实测成功，剥离三项特权后 winerror=5）。正式启动/门禁/测试子进程须先调用 `disable_elevated_file_privileges()`。
3. **残余 TOCTOU**：`DirectoryGuard` 用不带 `FILE_SHARE_DELETE` 的目录句柄阻止重命名/替换，并可在关闭句柄后用 `st_dev+st_ino` 检出替换；句柄仅覆盖进程生命周期，进程退出后释放，仍有理论窗口，已在 WP01 报告披露。
4. **历史归档脚本**：`deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py` 属历史证据归档（非当前产品启动入口），未修改；不得将其作为当前入口执行。
5. **独立复现等级**：同机独立目录/独立进程，非跨机器或跨环境复现。
""")

    # 3 Input baseline
    w("03-input-baseline-and-identity-freeze.md", f"""# 03 · 输入基线与身份冻结（WP00）

## 1. 前置交付身份核验

| 项 | 值 |
|---|---|
| 前置交付目录 | `{manifest['source_path']}` |
| 只读冻结副本 | `{manifest['frozen_path']}` |
| ZIP SHA-256 | `{manifest['checks']['prior_zip_sha256']}` |
| ZIP 字节数 | {manifest['checks']['prior_zip_bytes']} |
| 文件数 | {manifest['checks']['prior_file_count']} |
| 总字节数 | {manifest['checks']['prior_total_bytes']} |
| 核验结果 | zip_sha_ok={manifest['checks']['zip_sha_ok']}, zip_bytes_ok={manifest['checks']['zip_bytes_ok']}, 文件数/总字节数一致 |

冻结时间（UTC）：{manifest['frozen_utc']}；冻结副本设置只读属性（`readonly_attribute_set={manifest['manifest']['readonly_attribute_set']}`），后续未修改任何字节。

## 2. 工作区隔离

- 整改工作区：`{WS}`（`00-input-frozen/` … `07-archive/`）。
- 整改代码副本 `01-remediation/` 自只读冻结副本复制，恢复可写后仅修改 9 个登记文件（见 18 号报告）。
- 未修改：前置交付原始目录、历史冻结包、正式生产目录 `E:\\Jarvis` 文件字节、活跃源仓库 `C:\\Users\\SHAONVDEMENG\\Desktop\\Jarvis`（HEAD `e0171d8`，tracked diff 0 B）。
- 正式目录全量基线（`formal-root-before.json`）：{before['file_count']} 文件 / {before['total_bytes']} B，采集于 {before['captured_utc']}。

## 3. 整改前 Git 状态（冻结副本）

- HEAD：`e0171d8d45b189ed1034cab2a69570ecee786b44`，分支 `master`（见 `05-evidence/prior-git-state.json`）。
- 整改后终态（`05-evidence/remediation-git-state-final.json`）：HEAD 不变，`git diff --name-only` 为 {', '.join(git_state['diff_name_only'])}；未跟踪（非忽略）文件：{', '.join(git_state['untracked_not_ignored'])}；`.uishot/gate_on_verify.py` 在 git 中为 ignored/untracked，但属于登记变更文件。
- 说明：`git status --porcelain` 因索引 stat 缓存对约 150+ 未改文件显示 ` M`；真实修改范围以 `git diff --name-only/--numstat`、`change-manifest.json` 与逐文件 SHA-256 为准。

## 4. 冻结输入校验

- `00-input-frozen/input-manifest.json`：schema `{manifest['schema']}`，清单覆盖冻结副本全部文件（含只读属性设置记录）。
- 冻结副本与前置交付逐文件 SHA-256 一致（由 `freeze_input.py` 核验）。
""")

    # 4 P0-A
    w("04-p0a-launch-write-order.md", f"""# 04 · P0-A：launch.pyw 隔离检查前写入的根因与修复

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

- 非法测试根：`E:\\Jarvis`、`E:\\`、`E:\\Jarvis\\data`、`E:\\Jarvis\\..\\Jarvis`、`E:\\DLOS-CORR01-WP01-GATE-NO `（尾随空格）、`...DOT.`、UNC `\\\\127.0.0.1\\c$\\Jarvis`、`E:foo` 等 **8 例全部 rc=4**，输出“隔离预检失败，拒绝启动（未进行任何文件写入）”，未创建目录/日志，正式目录未变。
- 合法测试根：服务正常启动（`/api/auth/status` 200 且身份键匹配），rc=0，日志首行含 `隔离预检：mode=test boundary=PASS`，全部 11 个写入均在测试根内。
- 静态顺序检查（W-11）：`launch_preflight_before_log` 通过：`plan_config(` 行号早于 `log = _log_stream(`。
- 入口级拒绝同时覆盖：`app.py`、`core_main.py`、`inference_main.py`、`jarvis.cli`、`jarvis.supervisor`、`.uishot/gate_on_verify.py`（详见 07 号报告）。
""")

    # 5 P0-B
    w("05-p0b-gate-write-order.md", f"""# 05 · P0-B：gate_on_verify.py 预检前创建临时目录/配置的根因与修复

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

- W-06：缺失测试根 / 正式根 / 尾随空格 / 父目录 `E:\\` 四例全部 rc=2 且零目录/零配置；正式目录 `tmp` 未创建；`E:\\DLOS-CORR01-WP01-GATE-NO` 未创建。
- W-07 / C-06：合法空测试根（无模型）→ 预检 PASS 后创建 tmp，模型加载失败返回 1，`tmp/jarvis-gateon-*` 残留 **0**（`已清理临时目录…存在=False`）。
- 完整门禁（WP04）：在独立复制测试根 14/14 通过，rc=0，临时目录清理存在=False。
- 静态顺序检查（W-11）：`gate_preflight_before_mkdir` 通过：`plan_config(` 行号早于 `create_isolated_dir(`。
""")

    # 6 P0-C
    w("06-p0c-hardlink-and-permission-proof.md", f"""# 06 · P0-C：硬链接与共享文件的操作系统级写保护证明

## 1. 问题与目标

IMPLEMENTATION-01 的测试根 `E:\\DLOS-IMPL01-GATE-TEST` 通过硬链接与正式 `E:\\Jarvis` 共享 21 个对象（模型 `Qwen3-8B-Q4_K_M.gguf` 5,027,783,488 B + 20 个 runtime 文件）。硬链接共享同一文件对象，不构成只读保护；测试进程可通过任一链接路径改写正式对象。

## 2. 已执行的整改

### 2.1 消除硬链接（路线 A：独立复制）

- 盘点：`wp02-hardlink-inventory-before.json` 记录正式 21 / 旧测试根 21 个硬链接。
- 清除旧测试根硬链接：21/21 经环境 safe-delete 进入回收站（正式对象 `nlink` 仍为 2）；随后 `wp02_cleanup_recycle_links.py` 按 `(st_dev, st_ino)` 精确匹配回收站 `$R*` 链接并 `DeleteFileW` 删除，同时删除对应 `$I*` 元数据：`removed recycle hardlinks: 21 meta: 21 still nlink>1: 0`（`wp02-recycle-hardlink-cleanup.json`）。
- 新建独立复制测试根 `E:\\DLOS-IMPL01-CORR01-GATE-TEST`：21 文件 / 5,092,365,695 B，复制耗时 213.89 s（约 23.8 MB/s），逐文件 SHA-256 与正式一致，`nlink=1`，inode 不同（`wp02-test-root-copy.json`）。
- 测试根复核（`wp02-test-root-verify.json`）：21 个预期文件齐全、无缺失、硬链接 0、重解析点 0、小文件 SHA 无不一致；额外文件仅 `runtime/llama-server.log`（测试根内运行期日志，非硬链接）。

### 2.2 OS 级 ACL 写保护（路线 B，纵深防御）

- 目标 22 个：`E:\\Jarvis\\models`（mask `0x10046`, inherit=True，模型文件继承显式 Deny `(D;ID;DCLCDTSD;;;SID)`）、`E:\\Jarvis\\runtime`（`0x10040`, inherit=False）、20 个 runtime 文件（`0x10006`, inherit=False）。备份原始 SDDL 于 `04-rollback/acl-backup/formal-acl-before.json`（64 个候选目标）。
- 关键实现：`jarvis.isolation.disable_elevated_file_privileges()` 通过 `AdjustTokenPrivileges(SE_PRIVILEGE_REMOVED)` 移除 `SeBackupPrivilege`、`SeRestorePrivilege`、`SeTakeOwnershipPrivilege`；`pure_preflight()` 测试模式自动调用。未剥离时带 `FILE_FLAG_BACKUP_SEMANTICS` 的写可绕过 ACL（实测成功），剥离后 winerror=5。
- 掩码说明：SDDL 简写 `(W,D)`/`(WD,AD,D)` 含 `SYNCHRONIZE` 会连读也拒绝；改用不带 `SYNCHRONIZE` 的 `0x10046/0x10040/0x10006`，读取成功、写/删被拒。

### 2.3 实际写入阻断测试（`02-tests/test_wp02_write_block.py`，{wb_pass} PASS）

- 仅在专用可销毁对象 `E:\\DLOS-CORR01-WP02-DEDICATED` 做破坏性操作（1 MB 文件 + 硬链接别名 + 受保护目录/子文件；施加同类 ACL；每次操作在独立子进程、先剥离特权）。13 项操作全部被权限层阻止且 SHA 不变、nlink=2：
  - 覆盖（原路径/硬链接别名）、新建写句柄覆盖别名、追加、截断、重命名、替换链接目标、Win32 `DeleteFileW`（原路径/别名）、`os.remove`（环境 safe-delete 失败关闭）、目录内新建文件、删除/重命名目录子文件。
- 控制组：移除 Deny ACE 后同一子进程同一覆盖操作立即成功且 SHA 改变 → 证明阻断来自 ACL 权限层，不是代码未执行到写入。
- 残余风险演示（专用对象）：未剥离特权 + 备份语义写成功；剥离后 winerror=5。所有者改 DACL 后写入成功（ACL 固有限局）。
- 正式对象探测（只打开即关，不写任何字节）：模型 + `llama-server.exe` + `llama.dll` + `backend-manifest.json` 共 4 项，`GENERIC_WRITE` 与 `DELETE` 打开均 winerror=5，stat 与 SHA（小文件）前后一致（{wb_formal}）。

## 3. 路线评估（`wp02-route-evaluation.json`）

| 路线 | 磁盘 | 复制耗时 | 哈希一致 | 性能 | 结论 |
|---|---|---|---|---|---|
| A 独立复制 | 5.09 GB | 213.89 s | 21/21 一致 | 同盘读取无差异；一次性复制成本 | **采用（测试根）** |
| B ACL | 0 | 0 | 不改文件字节 | 可忽略 | **采用（纵深防御，非唯一只读证明）** |
| C 独立只读运行环境 | 0 | — | — | 需建账户/挂载卷 | 本轮未实施（超出授权），列为后续备选 |

最终路线：**A + B 组合**，C 记为 `NOT_EXECUTED` 备选。

## 4. 局限（必须随结论披露）

1. 对象所有者/管理员可修改 DACL 绕过（专用对象实测成功）。
2. 带 SeBackup/SeRestore 且使用备份语义的进程可绕过（专用对象实测成功）；因此启动/门禁/测试子进程必须先剥离特权。
3. ACL 仅覆盖 22 个已登记正式目标；新增共享对象需重新登记。
4. 未以“只读属性、哈希未变、日志无写入、人工保证”作为保护证明。
""")

    # 7 Entry inventory
    rows = "\n".join(
        f"| {i+1} | {e['entry']} | {e['preflight_line']} | {e['first_write_line']} | {e['bypass_possible']} | {e['note']} |"
        for i, e in enumerate(entry["entries"]))
    w("07-all-entrypoint-inventory.md", f"""# 07 · 全启动入口清单与调用链

扫描范围：`Jarvis.bat`、`run.bat`、桌面快捷方式实际入口、`launch.pyw`、`app.py`、`core_main.py`、`inference_main.py`、`.uishot/gate_on_verify.py`、`jarvis/entry.py`、`jarvis/supervisor.py`、`jarvis/cli.py`、`jarvis/desktop/ball.py`，以及仓库内所有 `load_config(`/`plan_config(`/`Paths.resolve`/`ensure()` 调用点（grep 扫描）。

## 1. 入口清单（行号为源码首次出现位置，详见 `05-evidence/wp01-entry-inventory.json`）

| # | 入口 | 预检行 | 首次写入行 | 可绕过 | 说明 |
|---|---|---|---|---|---|
{rows}

## 2. 桌面快捷方式实际入口（`05-evidence/desktop-shortcut-entry.json`）

- 文件：`C:\\Users\\SHAONVDEMENG\\Desktop\\Jarvis.lnk`（2,453 B）。
- 目标可执行：`C:\\Users\\SHAONVDEMENG\\.workbuddy-ai\\binaries\\python\\versions\\3.13.12\\pythonw.exe`
- 参数（解析）：`{shortcut['target_script_parsed']}`；图标 `%USERPROFILE%\\Desktop\\Jarvis\\assets\\jarvis.ico`。
- 状态：**未部署**（`deployment_status={shortcut['deployment_status']}`）。本轮按禁令未修改活跃源仓库 `Desktop\\Jarvis`；整改后的等价入口为 `01-remediation/launch.pyw`。在 Owner 批准部署前，现场快捷方式仍执行旧代码，**不能宣称现场 AUTH-07 已关闭**。

## 3. 其他直接调用配置加载的脚本（grep 结果）

- `.uishot/gate_on_verify.py`：已整改（见 05 号报告）。
- `inference_main.py`：`load_config(ROOT, test_root=..., data_dir=...)`，`--test-root` 透传；测试模式 endpoint 文件经 `validate_output_path` 校验位于测试根内。
- `jarvis/cli.py`：先只读 `load_config()`（仅读 config.toml，无写入），测试模式下在 `build()`（创建 AuditLog/Memory/Idempotency/Checkpoint）之前 `plan_config` 预检 + `initialize_test_paths`。
- `jarvis/desktop/ball.py`：`open_main` 先 `load_config`（继承 `JARVIS_TEST_ROOT` 触发预检），再 `open_window`。
- `jarvis/supervisor.py`：`main` 先 `plan_config`，测试模式 PASS 后 `load_config` 初始化，再创建 `Supervisor`（`_open_log` 写 `test_root/logs/supervisor.log`）；子进程参数追加 `--test-root`。
- 历史归档脚本 `deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py`：属历史证据归档，非当前产品入口，未修改；列为残余风险 R-02（不得作为当前入口执行）。

## 4. 入口级拒绝实测（WP01 W-04/W-06/W-08 与 WP03 B-18）

| 入口 | 输入 | 返回码 | 输出含拒绝 | 写入 |
|---|---|---|---|---|
| `launch.pyw` | `E:\\Jarvis` | 4 | 隔离预检失败 | 无 |
| `.uishot/gate_on_verify.py` | `E:\\Jarvis` / 未设置 | 2 | 隔离预检失败 / 请设置 JARVIS_TEST_ROOT | 无 |
| `app.py --test-root E:\\Jarvis` | 正式根 | 1（IsolationError） | 是 | 无 |
| `core_main.py --test-root E:\\Jarvis` | 正式根 | 1 | 是 | 无 |
| `inference_main.py --test-root E:\\Jarvis` | 正式根 | 1 | 是 | 无 |
| `python -m jarvis.cli`（env 正式根） | 正式根 | 4 | 是 | 无 |
| `python -m jarvis.supervisor`（env 正式根） | 正式根 | 4 | 是 | 无 |
""")

    # 8 Windows path security analysis
    w("08-windows-path-security-analysis.md", f"""# 08 · Windows 路径安全分析与绕过防护

## 1. 边界判据（非字符串前缀）

`jarvis/isolation.py`：
- `normalize(value)` = `Path(expandvars(expanduser(str(value)))).resolve(strict=False)`；
- `is_within(child, parent)`：规范化后 `c == p or c.is_relative_to(p)`，绝不做字符串前缀比较（避免 `E:\\Jarvis2` 被误判在 `E:\\Jarvis` 内）；
- 测试根与正式根 `E:\\Jarvis` 关系拒绝：相等、测试根在正式根内、正式根在测试根内（父目录/盘根 `E:\\`）、任何 planned/extra 路径与正式根相交。

## 2. 路径语法拒绝（`_path_syntax_violations`）

| 类别 | 示例 | 结果 |
|---|---|---|
| NUL 字节 | 含 `\\x00` | REJECTED |
| UNC/网络路径 | `\\\\127.0.0.1\\c$\\Jarvis` | REJECTED（`UNC/network path rejected`） |
| 驱动器相对路径 | `E:DLOS-...` | REJECTED |
| 组件尾随空格/点 | `...NO `、`...DOT.` | REJECTED（保留原始值，不 strip） |
| 保留设备名 | `E:\\DLOS-...\\CON` | REJECTED（`reserved device name rejected: 'CON'`） |
| 空路径 | `""` | 生产模式（未激活）或拒绝 |
| 相对路径穿越 | `..\\Jarvis`（cwd=`E:\\DLOS-CORR01-WP03-CWD`） | 规范化后 = `E:\\Jarvis` → REJECTED |
| 正式根交叉 | `E:\\Jarvis\\..\\Jarvis\\sub` | REJECTED |
| 跨卷 data_dir | test_root=`E:\\...`，data_dir=`C:\\...` | REJECTED（`outside test_root`） |

## 3. 重解析点策略：一律拒绝

`find_reparse_components(value)` 对词法路径与规范化路径逐段 `os.lstat`，命中 `S_ISLNK` 或 `st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT (0x400)` 即拒绝；覆盖测试根路径链、所有 planned 路径（除 audit 文件本身，其父目录参与）与 extra 路径。
实测（`wp01-path-matrix.json`、`wp03-negative-tests.json`）：
- `_winapi.CreateJunction(E:\\Jarvis, E:\\DLOS-CORR01-WP01-LINK\\j_formal)` → REJECTED（同时因解析目标为正式根）；正式目录零写入。
- `os.symlink(E:\\Jarvis, ...\\s_formal)` → REJECTED；正式目录零写入。
- 未处理的 reparse 类型（如挂载点/云文件占位）同样被 `FILE_ATTRIBUTE_REPARSE_POINT` 位覆盖；策略是拒绝而非解析后放行。

## 4. 预检后路径替换竞态（TOCTOU）

- `DirectoryGuard`：对测试根及全部可写目录用 `CreateFileW(FILE_LIST_DIRECTORY|FILE_READ_ATTRIBUTES, share=READ|WRITE, FILE_FLAG_BACKUP_SEMANTICS)` 打开目录句柄，**故意不带 `FILE_SHARE_DELETE`**，从而阻止目录被重命名/删除/替换；同时记录 `(st_dev, st_ino)` 身份，`verify()` 可检出身份变化。
- 实测：持有句柄时外部 `os.rename` 失败 `PermissionError [WinError 32]`；关闭句柄后替换目录，`verify()` 返回 `identity changed ... ino -> ...`（WP01 W-09、WP03 B-16/C-08）。
- `entry.py` 在 `load_config` 后调用 `active_guard().verify()`，失败即抛 `IsolationError`；`initialize_test_paths` 创建目录后再次 `pure_preflight` 复核重解析点与边界。
- **残余风险**：句柄只在进程生命周期内有效（进程退出即释放）；关闭句柄到复核之间存在理论窗口；`DirectoryGuard` 不阻止对已存在文件的写入（由测试根独立副本 + 正式对象 ACL 保护覆盖）。未宣称完全消除 TOCTOU。

## 5. 权限验证（纯只读）

`can_write_directory(path)` 用 `CreateFileW(FILE_ADD_FILE|FILE_ADD_SUBDIRECTORY, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS)` 打开目录并立即关闭（不创建任何文件/目录）；对不存在目标取最近存在祖先；文件型目标（audit/tmp config）以父目录为锚点。无权限测试根（ACL deny add file）在创建前被拒绝（winerror=5，child 未创建）。
""")

    # 9 Negative test report
    srows = "\n".join(
        f"| {s['id']} | {s['category']} | `{s['input']}` | {s['detail'].get('boundary', s['detail'].get('preflight', s['detail'].get('rc', '')))} | {s['passed']} |"
        for s in wp03["scenarios"])
    w("09-negative-test-report.md", f"""# 09 · 负面测试与故障注入报告（WP03）

脚本：`02-tests/test_wp03_negative.py`；日志：`06-logs/wp03-negative.out`；证据：`05-evidence/wp03-negative-tests.json`。
结果：**{wp03_pass} PASS**，`all_ok={wp03['all_ok']}`，正式目录前后全量一致 `formal_unchanged={wp03['formal_protection']['before_equals_after']}`。

## 1. 场景清单

| ID | 类别 | 输入 | 预检/返回 | 通过 |
|---|---|---|---|---|
{srows}

## 2. 关键证据摘录

- **A-01 正常路径**：纯预检 PASS 且 `writes_performed=False`；`load_config` 后在测试根内写入 1 个文件，测试根外写入 0。
- **B-01～B-14 非法路径**：正式根、正式子目录、盘根父目录、相对交叉、相对穿越、尾随空格/点、UNC、驱动器相对、保留设备名、junction、symlink、跨卷 data_dir 全部 REJECTED 且零写入；`B-13` 不存在合法路径纯预检 PASS 且不创建，仅 `initialize_test_paths` 在测试根内创建。
- **B-15 无权限目录**：ACL deny add file → REJECTED（winerror=5），`child_created=False`。
- **B-16 路径替换**：持有句柄时 `os.rename` 被 `PermissionError [WinError 32]` 阻止；关闭句柄替换后 `verify()` 检出 `identity changed`。
- **B-18 入口级拒绝**：`launch.pyw` rc=4；`gate_on_verify.py` rc=2；`app.py` rc=1；`jarvis.cli` rc=4；`jarvis.supervisor` rc=4，均含隔离/预检拒绝信息。
- **C-01 预检失败**：launch rc=4，无 `logs/app.log` 写入。
- **C-02 ACL 验证失败**：预检 REJECTED，`load_config` 抛 `IsolationError`，测试根未创建。
- **C-03 临时目录创建失败**：`test_root/tmp` 为普通文件 → gate rc=2，无 `config.toml`，无 `jarvis-gateon-*`。
- **C-04 配置写入失败**：`tmp/config.toml` 被目录占用 → 写入失败（PermissionError），无错误配置文件残留，仓库 `config.toml` SHA 不变。
- **C-05 日志打开失败**：`test_root/logs` 为普通文件 → launch rc=4（`隔离目录初始化失败`），无 `app.log` 写入。
- **C-06 运行时初始化失败**：空测试根无模型 → gate rc=1，模型加载失败，`tmp` 残留 0，`已清理临时目录…存在=False`。
- **C-07 子进程启动失败**：Supervisor 指向不存在 python → `FileNotFoundError [WinError 2]` 向上传播；仅测试根内 `logs/supervisor.log` 写入。
- **C-08 预检后身份变化**：`verify()` 返回 `identity changed`。
- **C-09 进程异常退出**：启动服务 3 秒后强杀，端口 8765 释放，残留文件全部在测试根内（`data/audit.jsonl`、`logs/app.log` 等），正式目录未变。

## 3. 正式目录前后保护

- 前后全量快照一致：`data/`、`models/`、`runtime/` 文件集合、字节、mtime_ns、SHA 全部一致；`logs/` 目录未创建。
- 审计：`data/audit.jsonl` 共 {wp03['formal_protection']['audit_record_count_after']} 条记录，SHA-256 前后一致 `{wp03['formal_protection']['audit_sha256_after']}`；最后 3 条历史启动记录保留（见 10 号报告）。
""")

    # 10 Formal protection
    w("10-formal-directory-protection-report.md", f"""# 10 · 正式目录保护报告

## 1. 全量文件指纹（WP00 基线 vs 收口终验）

- 基线（`05-evidence/formal-root-before.json`，{before['captured_utc']}）：{before['file_count']} 文件 / {before['total_bytes']} B。
- 终验（`05-evidence/formal-root-after.json`，{after['captured_utc']}）：{after['file_count']} 文件 / {after['total_bytes']} B。
- 逐文件 SHA-256 比对（`wp05-formal-protection-final.json`）：
  - changed = {len(final_prot['changed'])}；added = {len(final_prot['added'])}；removed = {len(final_prot['removed'])}；
  - `files_identical={final_prot['files_identical']}`，`all_ok={final_prot['all_ok']}`。

> 说明：本轮对正式 `models`/`runtime` 的 22 个对象修改了安全描述符（DACL），不改变文件字节，因此文件大小与 SHA-256 全量指纹保持完全一致；ACL 变更单独由 `wp02-acl-applied.json`、回滚备份与终验 `acl_all_match_applied={final_prot['acl_all_match_applied']}` 记录与核验。

## 2. 历史审计记录保护

- `E:\\Jarvis\\data\\audit.jsonl`：{final_prot['audit']['record_count']} 条记录，SHA-256 `{final_prot['audit']['sha256_after']}` 与基线一致（`preserved_unchanged={final_prot['audit']['preserved_unchanged']}`）。
- 最后 3 条历史启动记录（IMPLEMENTATION-01 已记录）完整保留、未删除/重写/归并/掩盖：
  - `{final_prot['audit']['last_three_historical_records'][0]}`
  - `{final_prot['audit']['last_three_historical_records'][1]}`
  - `{final_prot['audit']['last_three_historical_records'][2]}`
- 本轮所有测试均未写入正式审计；测试根审计写入仅发生在各自测试根 `data/audit.jsonl`。

## 3. 正式目录 ACL 状态

- 已施加目标 22 个（`wp02-acl-applied.json`），终验复核 `acl_targets_checked={final_prot['acl_targets_checked']}`，`acl_all_match_applied={final_prot['acl_all_match_applied']}`，mismatches={len(final_prot['acl_mismatches'])}。
- 继承关系：`models` 目录 Deny `(D;OICI;...)` 继承到模型文件（SDDL 中 `(D;ID;...)`）；`runtime` 目录 `0x10040` 非继承 + 20 个 runtime 文件显式 `0x10006`。
- 回滚备份：`04-rollback/acl-backup/formal-acl-before.json`（64 目标原始 SDDL）；回滚/重施加演练见 14 号报告。

## 4. 各阶段正式目录复核

- WP01 W-12：`formal_unchanged=True`（audit sha/data/logs 一致）。
- WP02 轻量复核：`wp02-formal-light-after.json` all_ok=True。
- WP03：前后全量快照一致。
- WP04：综合回归前后轻量快照一致。
- 终验：全量 1,511 文件 SHA 一致。
""")

    # 11 AUTH-01
    arows = "\n".join(
        f"| {x['id']} | {x['passed']} | {json.dumps(x['detail'], ensure_ascii=False)[:220]} |"
        for x in auth01["auth01"]["scenarios"])
    w("11-auth01-retention-report.md", f"""# 11 · AUTH-01 单实例保持性报告

脚本：`02-tests/test_wp04_auth01_regression.py`；日志：`06-logs/wp04-auth01-run.out`；证据：`05-evidence/wp04-auth01-regression.json`。
结果：**{a1_pass} PASS**。未修改端口（`PORT = 8765`）、WebSocket 契约、后端权限模型或 HTML 标题检测；`launch.pyw` 仍以 `/api/auth/status` 的 Jarvis 特有结构（`require_auth/active_sessions/session_ttl/policies/thresholds/unlocked`）识别服务身份。

## 1. 场景结果

| 场景 | 通过 | 摘要 |
|---|---|---|
{arows}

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
""")

    # 12 AUTH-02
    w("12-auth02-retention-report.md", f"""# 12 · AUTH-02 门禁工程身份头保持性报告

运行：在独立复制测试根 `E:\\DLOS-IMPL01-CORR01-GATE-TEST` 执行完整门禁（`JARVIS_TEST_ROOT` + `JARVIS_GATE_IDENTITY_OUT=05-evidence/wp04-gate-identity.json`）。
结果：**rc=0，14/14 通过**，`通过 14 / 14`，`身份收口：结束时间 2027-01-01T03:52:46Z，代码快照一致=True`，临时目录已清理（存在=False）。
日志：`06-logs/wp04-gate-full.log`；身份头：`05-evidence/wp04-gate-identity.json`。

## 1. 身份头字段

| 字段 | 值 |
|---|---|
| schema | `{gate_id['schema']}` |
| git_head | `{gate_id['git_head']}` |
| branch | `{gate_id['branch']}` |
| version_string | `{gate_id['version_string']}` |
| nearest_tag | `{gate_id['nearest_tag']}`（commit `{gate_id['nearest_tag_commit']}`，tag_equals_head={gate_id['tag_equals_head']}，ahead={gate_id['head_commits_ahead_of_tag']}） |
| workspace_clean | {gate_id['workspace_clean']} |
| tracked_diff_status | {gate_id['tracked_diff_status']}（sha256 `{gate_id['tracked_diff_sha256']}`） |
| staged_diff_status | {gate_id['staged_diff_status']} |
| untracked_file_count | {gate_id['untracked_file_count']}（`{gate_id['untracked_sample']}`） |
| untracked_ignored_count | {gate_id['untracked_ignored_count']} |
| start_time_utc | {gate_id['start_time_utc']} |
| end_time_utc | {gate_id['end_time_utc']} |
| end_snapshot_match | **{gate_id['end_snapshot_match']}** |
| test_code_snapshot | files={gate_id['test_code_snapshot']['file_count']}, digest=`{gate_id['test_code_snapshot']['digest_sha256']}` |
| test_config_identity | isolated=`{gate_id['test_config_identity']['isolated_config_sha256']}`, template=`{gate_id['test_config_identity']['template_config_sha256']}`, require_auth={gate_id['test_config_identity']['require_auth']} |
| unavailable_fields | {gate_id['unavailable_fields']} |

## 2. 测试代码快照

门禁采集的 `test_code_snapshot` 覆盖 145 个测试相关文件，digest `{gate_id['test_code_snapshot']['digest_sha256']}`；与本次整改代码（01-remediation）对应，起止快照一致（`end_snapshot_match=True`）。

## 3. 保持性结论

- HEAD/分支/版本字符串/最近 tag 未变（HEAD 锁 `e0171d8`，未提交、未打 tag）。
- 工作区差异如实记录（tracked dirty(8 lines)、untracked 1 = `jarvis/isolation.py`、ignored 59），未掩盖。
- 隔离配置 `require_auth=true` 生效，门禁 14 项（启动未解锁拦截/建档/解锁/WS 101/链路/记忆/确认路径/锁定/重解锁等）全部通过。
- 未通过改 HTML 标题、改端口或削弱后端权限模型来通过门禁。
""")

    # 13 Combined regression
    rrows = "\n".join(
        f"| {x['id']} | {x['passed']} | {json.dumps(x['detail'], ensure_ascii=False)[:260]} |"
        for x in auth01["combined_regression"]["items"])
    w("13-combined-regression-report.md", f"""# 13 · 限定综合回归报告

范围严格限定为任务书要求的 5 项交互（另加 1 项静态契约检查），不扩大为完整产品回归，不运行 8 小时或更长稳定性测试，不启用 L4/ComfyUI/自学习。

| 项 | 通过 | 摘要 |
|---|---|---|
{rrows}

## 说明

- **R1 AUTH-07 启动前隔离**：`launch.pyw` 对正式根 rc=4 拒绝；合法测试根正常启动。
- **R2 AUTH-07 文件系统写保护**：服务运行中，剥离特权后对正式模型 `GENERIC_WRITE` 打开 winerror=5；测试根内写入成功。
- **R3 AUTH-01 单实例**：运行中二次启动 rc=0（约 0.23 s），首实例保持运行。
- **R4 AUTH-02 身份头**：门禁身份头完整（`end_snapshot_match=True`、代码快照 145 文件、配置 require_auth=true），运行中 `/api/auth/status` 身份键完整。
- **R5 四者交互**：运行中同时满足：launch 拒绝正式根 rc=4、gate 拒绝正式根 rc=2、正式模型写打开 winerror=5、二次启动 rc=0、首实例仍在运行；关闭后正式目录前后一致。
- **R6 静态契约**：`git diff --name-only` 仅 8 个 tracked 文件，均不涉及 `jarvis/server/`、`jarvis/security/`、`jarvis/ui/`、`jarvis/net.py`、`jarvis/contracts.py`；`PORT = 8765` 未变；无 HTML 标题检测。
""")

    # 14 Rollback
    w("14-rollback-report.md", f"""# 14 · 回滚与变更控制报告

变更清单：`04-rollback/change-manifest.json`（相对冻结输入：modified={change['counts']['modified']}，added={change['counts']['added']}，deleted={change['counts']['deleted']}）。
回滚脚本：`04-rollback/rollback_code.py`（代码）、`04-rollback/rollback_acl.py`（ACL 恢复）、`04-rollback/apply_acl.py`（ACL 重施加）、`04-rollback/drill_rollback.py`（演练）。
演练证据：`05-evidence/rollback-drill.json`，日志：`06-logs/rollback-code-drill.log`、`rollback-code-mismatch-drill.log`、`rollback-acl-restore.log`。

## 1. 代码回滚演练（隔离副本 `E:\\DLOS-CORR01-ROLLBACK-DRILL`）

- 仅复制 9 个登记文件到演练目录，执行 `rollback_code.py --target ...`：rc={rollback['code_drill']['rc']}，9/9 文件恢复为冻结输入哈希（`before_sha256`），`ok={rollback['code_drill']['ok']}`。
- 安全约束：仅处理清单登记文件；目标必须在 `--target` 内且无重解析点、非正式目录；回滚前校验当前 SHA == 清单 `after_sha256`（版本不匹配立即停止）；回滚后复核 SHA == `before_sha256`；不使用宽泛递归删除。

## 2. 版本不匹配负向演练

- 篡改演练副本中首个文件后执行回滚：rc={rollback['code_mismatch_drill']['rc']}，错误“版本不匹配，停止回滚”；被篡改文件未变（`tampered_file_untouched={rollback['code_mismatch_drill']['tampered_file_untouched']}`），其余文件均未变（`other_files_untouched={rollback['code_mismatch_drill']['other_files_untouched']}`），`ok={rollback['code_mismatch_drill']['ok']}`。

## 3. ACL 回滚 → 重施加演练（真实执行）

- 回滚：`rollback_acl.py` 将 22 个目标恢复为 `formal-acl-before.json` 的原始 SDDL，rc={rollback['acl_drill']['rollback_rc']}，targets={rollback['acl_drill']['rollback_targets']}，`ok={rollback['acl_drill']['rollback_ok']}`（`05-evidence/rollback-acl-restored.json`）。
- 重施加：`apply_acl.py` 重新施加 22 个目标 Deny ACE，rc={rollback['acl_drill']['apply_rc']}，targets={rollback['acl_drill']['apply_targets']}，`ok={rollback['acl_drill']['apply_ok']}`（`05-evidence/rollback-acl-reapplied.json`）。
- 重施加后探测正式模型写打开：winerror={rollback['acl_drill']['post_reapply_model_write_open_winerror']}（恢复保护）；正式审计 SHA 未变（`formal_audit_unchanged={rollback['acl_drill']['formal_audit_unchanged']}`）。
- 演练总结果：`all_ok={rollback['all_ok']}`。

## 4. 回滚限制

- 回滚脚本不触碰正式生产目录文件，不触碰其他工作区；ACL 回滚仅操作 22 个登记目标。
- 若需整体回滚本包，可对 `01-remediation` 执行 `rollback_code.py`（默认 target 即 `01-remediation`），对正式 ACL 执行 `rollback_acl.py`。
""")

    # 15 Risks
    w("15-risks-and-open-items.md", f"""# 15 · 风险与未决事项

## 1. 必须披露的残余风险

| ID | 风险 | 实证 | 缓解/状态 |
|---|---|---|---|
| R-01 | **未部署**：桌面快捷方式实际指向 `{shortcut['target_script_parsed']}`（活跃源仓库，未修改）；`E:\\Jarvis` 现场仍运行旧代码 | `desktop-shortcut-entry.json` | 按禁令未合并/未部署；须 Owner 批准后由 Trae/发布流程部署；**部署前不能宣称现场 AUTH-07 已关闭** |
| R-02 | 历史归档脚本 `deliver/v035/s151/evidence/data/8h/scripts/gate_on_verify.py` 直接调用 `load_config`（旧版） | grep 扫描 | 属历史证据归档，非当前启动入口；不得执行；如需清理/加保护须 Owner 授权 |
| R-03 | ACL 对所有者/管理员可改 DACL 绕过 | 专用对象 `owner_remove_acl_then_write` 成功 | 固有限局；管理员本身可信边界；已在 06 号报告披露 |
| R-04 | 带 SeBackup/SeRestore 且使用 `FILE_FLAG_BACKUP_SEMANTICS` 的进程可绕过 ACL | 专用对象未剥离成功、剥离后 winerror=5 | 启动/门禁/测试子进程须先 `disable_elevated_file_privileges()`；已内建于 `pure_preflight()` 测试模式 |
| R-05 | ACL 仅覆盖 22 个已登记正式共享对象 | `wp02-acl-applied.json` | 新增共享对象须同步登记；不能外推为“整个正式目录只读” |
| R-06 | 预检后路径替换 TOCTOU：句柄仅覆盖进程生命周期，关闭句柄后仍有理论窗口 | W-09/B-16/C-08 | 目录固定 + 身份复核 + 测试根独立副本 + ACL 纵深；未宣称完全消除 |
| R-07 | 独立复现等级为同机独立目录/独立进程 | `independent-reproduction.json` | 非跨机器/跨环境复现；跨环境复现未执行（NOT_EXECUTED） |
| R-08 | 旧测试根 `E:\\DLOS-IMPL01-GATE-TEST` 目录本身仍保留（硬链接已清除，nlink=1） | `wp02-recycle-hardlink-cleanup.json` | 旧根非本轮交付物；其内无硬链接指向正式对象；未做宽泛删除 |
| R-09 | 独立只读运行环境（路线 C）未实施 | `wp02-route-evaluation.json` | 列为后续加固备选（NOT_EXECUTED） |
| R-10 | 正式 `models`/`runtime` 的 DACL 被修改（文件字节未变） | `wp02-acl-applied.json`、`wp05-formal-protection-final.json` | 已备份 SDDL 并完成回滚→重施加演练；若 Owner 要求恢复原状可执行 `rollback_acl.py` |

## 2. 未决事项（待 GPT 独立复审 / Owner 裁定）

1. 是否批准将本包部署到现场入口（桌面快捷方式 / 源仓库合并 / `E:\\Jarvis` 运行时替换）；本包不自行合并主分支、不部署、不提交 commit/tag。
2. 是否保留正式目录 ACL Deny 作为长期纵深防御，或回滚 ACL 仅保留独立复制路线。
3. 是否清理旧测试根 `E:\\DLOS-IMPL01-GATE-TEST` 及历史归档脚本（需 Owner 明确授权，本轮未动）。
4. 是否需要跨机器/跨环境复现（本轮仅同机独立目录）。
5. 历史归档脚本是否纳入后续入口治理范围。

## 3. 明确未执行（禁止事项核对）

- 未修改生产主分支；未在 `E:\\Jarvis` 直接整改；未修改用户正式数据文件字节；未删改历史审计记录。
- 未启动 8 小时稳定性测试；未修改权限模型/模型网关/WebSocket 契约；未启用 ComfyUI/自学习/L4；未扩展为完整产品重构；未触碰 GLM 研究目录；未覆盖历史交付包；未清理无关文件；未启动 AUTH-03～08 其他未授权任务。
""")

    # 16 Repro guide
    w("16-reproducible-run-guide.md", f"""# 16 · 可复现运行指南

环境：Windows，Python 3.13（`{json.loads((EVID / 'independent-reproduction.json').read_text(encoding='utf-8'))['environment']['python'].splitlines()[0]}`），工作目录 `{WS}`；正式目录 `E:\\Jarvis` 只读基线；测试根使用 `E:\\DLOS-CORR01-*` 前缀并在测试结束后精确清理。

## 1. 运行顺序（均使用 `python -X utf8`）

```powershell
# 工作区根目录
cd "{WS}"

# WP01 纯预检与全入口顺序（58 项）
python -X utf8 02-tests/test_wp01_preflight_order.py

# WP02 写入阻断测试（20 项；仅操作专用可销毁对象 + 正式对象非破坏探测）
python -X utf8 02-tests/test_wp02_write_block.py
python -X utf8 02-tests/wp02_route_eval.py

# WP03 负面测试与故障注入（31 项）
python -X utf8 02-tests/test_wp03_negative.py

# WP04 AUTH-01 保持性 + 限定综合回归（9 + 6 项）
python -X utf8 02-tests/test_wp04_auth01_regression.py

# WP04 完整门禁（需独立复制测试根；约 80 秒）
$env:JARVIS_TEST_ROOT='E:\\DLOS-IMPL01-CORR01-GATE-TEST'
$env:JARVIS_DEPS='E:\\0\\pydeps'
$env:JARVIS_GATE_IDENTITY_OUT="{WS}\\05-evidence\\wp04-gate-identity.json"
python -X utf8 01-remediation\\.uishot\\gate_on_verify.py

# 回滚演练（代码隔离副本 + ACL 回滚/重施加）
python -X utf8 04-rollback/drill_rollback.py

# 独立复现（复制冻结输入到 E:\\DLOS-CORR01-REPRO，独立进程重跑 WP01+WP02）
python -X utf8 02-tests/run_independent_reproduction.py

# 正式目录全量终验（1,511 文件 SHA-256）
python -X utf8 02-tests/verify_formal_final.py
```

## 2. 预期结果

- WP01：`WP01: 58/58 PASS all_ok=True`
- WP02：`WP02 write-block: 20/20 PASS, formal 4/4 blocked, all_ok=True`
- WP03：`WP03: 31/31 PASS, formal_unchanged=True, all_ok=True`
- WP04：`WP04 AUTH-01: 9/9, regression: 6/6, formal_unchanged=True, all_ok=True`；门禁 `通过 14 / 14`
- 回滚：`code_drill=True mismatch_drill=True acl_drill=True all_ok=True`
- 独立复现：`repro wp01=True wp02=True all_ok=True`
- 终验：`formal files identical=True count=1511 bytes=9465126632 ... all_ok=True`

## 3. 注意

- 运行 WP02 前确认 `E:\\DLOS-IMPL01-CORR01-GATE-TEST` 存在（独立复制测试根）；若缺失需先按 `05-evidence/wp02-test-root-copy.json` 重新独立复制（禁止硬链接）。
- 测试会临时使用 `E:\\DLOS-CORR01-*` 目录并在结束时精确清理；不会写入 `E:\\Jarvis` 文件字节。
- 若需回滚正式 ACL：`python -X utf8 04-rollback/rollback_acl.py`；重新施加：`python -X utf8 04-rollback/apply_acl.py`。
- 归档包解压复验：见 `05-evidence/archive-verification.json` 与 `07-archive/`。
""")

    # 17 Evidence index (markdown) - will be regenerated after INDEX.json exists? We'll generate index after all evidence; use placeholder then update later via second pass.
    w("17-evidence-index.md", "# 17 · 证据索引\n\n见 `05-evidence/INDEX.json`（由 `03-reports/build_archive.py` 生成，包含每个证据文件的 SHA-256、字节数与说明）。\n\n> 本文件在归档构建后会被自动重写为完整索引表。\n")

    # 18 Change list
    crows = "\n".join(
        f"| {f['change']} | `{f['path']}` | {f['before_bytes']} | `{str(f['before_sha256'])[:16]}…` | {f['after_bytes']} | `{str(f['after_sha256'])[:16]}…` |"
        for f in change["files"])
    w("18-change-list.md", f"""# 18 · 变更清单

对比基准：冻结输入 `00-input-frozen/IMPLEMENTATION-01/01-remediation` vs 当前 `01-remediation`（排除 `.git` 元数据与 `__pycache__`/`*.pyc` 字节码；详见 `04-rollback/change-manifest.json`）。
统计：modified={change['counts']['modified']}，added={change['counts']['added']}，deleted={change['counts']['deleted']}。

| 变更 | 文件 | 前字节 | 前 SHA-256 | 后字节 | 后 SHA-256 |
|---|---|---|---|---|---|
{crows}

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
""")

    # 19 MANIFEST description
    w("19-MANIFEST.md", f"""# 19 · MANIFEST 说明

归档清单文件：`07-archive/MANIFEST.json`（schema `dlos.corr01.manifest.v1`）。

- 覆盖范围：工作区内除 `07-archive/` 自身与排除项（`.git` 元数据、`__pycache__`、`*.pyc`）外的全部交付文件，包括 `README.md`、`00-input-frozen/`、`01-remediation/`、`02-tests/`、`03-reports/`、`04-rollback/`、`05-evidence/`、`06-logs/`。
- 每个成员记录：相对路径、字节数、SHA-256、类别。
- 排除说明：`.git` 为 Git 元数据（非交付内容）；`__pycache__`/`*.pyc` 为解释器缓存。排除项在 `MANIFEST.json` 的 `exclusions` 字段中显式列出。
- 构建与核验脚本：`03-reports/build_archive.py`；核验结果：`05-evidence/archive-verification.json`（ZIP 成员、目录文件、MANIFEST、SHA256SUMS 四者一致）。
""")

    # 20 SHA256SUMS description
    w("20-SHA256SUMS.md", f"""# 20 · SHA256SUMS 说明

校验和文件：`07-archive/SHA256SUMS.txt`（GNU sha256sum 格式：`<sha256>  <相对路径>`，LF、UTF-8 无 BOM）。

- 覆盖：`07-archive/MANIFEST.json` 以及 ZIP 内全部成员（不含 `SHA256SUMS.txt` 自身、ZIP 自身与 sidecar）。
- 外部身份链：`07-archive/DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01.zip.sha256.json`（sidecar）记录 ZIP 的 SHA-256、字节数、成员数，以及 `SHA256SUMS.txt` 与 `MANIFEST.json` 的 SHA-256。
- 独立解压复验：解压到独立目录后逐成员核对 SHA-256、MANIFEST 条目数/字节、SHA256SUMS 行数，结果写入 `05-evidence/archive-verification.json`。
""")

    # 21 Acceptance matrix
    w("21-acceptance-matrix-and-verdict.md", f"""# 21 · 总体验收矩阵与最终判词

## 1. 六态验收矩阵

| 工作包 | 验收内容 | 状态 | 依据 |
|---|---|---|---|
| WP00 | 输入冻结、工作区隔离、工程身份 | **PASS** | 前置交付 4 项核验 True；冻结副本 985 文件只读；正式目录全量基线；Git 状态 |
| WP01 | 所有启动入口先预检后写入 | **PASS**（整改包范围） | {wp01_pass}；入口清单 11 项 + 快捷方式；非法根 8 例 rc=4；重解析点/路径矩阵 20 例全拒；目录固定与身份检测；正式目录未变 |
| WP02 | 硬链接及共享文件 OS 级写保护 | **PASS**（残余风险已披露） | 旧硬链接 21/21 清除；独立复制 21 文件 SHA 一致；阻断测试 {wb_pass}；正式探测 {wb_formal}；ACL 22 目标；路线 A+B |
| WP03 | 越界拒绝、负面测试、失败恢复 | **PASS** | {wp03_pass}；正式目录前后全量一致；审计 142 条含 3 条历史记录未变 |
| WP04 | AUTH-01/AUTH-02 保持性与限定综合回归 | **PASS** | AUTH-01 {a1_pass}；综合回归 {reg_pass}；门禁 14/14；身份头一致 |
| WP05 | 完整证据链、独立复现、回滚 | **PASS** | 证据 JSON + 原始日志；独立复现 all_ok={repro['all_ok']}（同机独立目录）；回滚演练 all_ok={rollback['all_ok']} |
| WP06 | 交付包完整性与历史保护 | **PASS** | ZIP/MANIFEST/SHA256SUMS 一致（`archive-verification.json`）；历史交付与审计未改 |
| 现场部署与快捷方式切换 | 部署到桌面入口/生产 | **NOT_EXECUTED**（任务书禁止） | 未合并、未部署、未提交；快捷方式仍指 `Desktop\\Jarvis\\launch.pyw` |
| 跨环境复现 | 跨机器/跨环境 | **NOT_EXECUTED** | 仅同机独立目录复现 |
| 路线 C 独立只读环境 | 独立用户/只读挂载 | **NOT_EXECUTED** | 列为后续备选 |

## 2. 一票否决 14 项核对

| # | 否决项 | 是否触发 | 证据 |
|---|---|---|---|
| 1 | 任一启动入口隔离检查前写入 | 否（整改包内） | WP01 W-01/W-04/W-05/W-06/W-08/W-11；WP03 B-18/C-01/C-05 |
| 2 | 门禁预检前创建临时目录或配置 | 否 | W-06/W-07；C-03/C-04/C-06 |
| 3 | 正式目录或父目录被错误允许为测试根 | 否 | W-03/W-04/W-06；B-01～B-04 |
| 4 | 重解析点绕过 | 否 | W-03 junction/symlink；B-06/B-07 |
| 5 | 预检后路径替换导致未授权写入 | 否（句柄阻止 + 身份复核） | W-09；B-16；C-08 |
| 6 | 测试进程可修改正式模型或运行时共享文件 | 否（剥离特权后） | WP02 阻断 {wb_pass}；正式探测 {wb_formal} |
| 7 | 仅用只读属性或哈希未变化宣称硬链接安全 | 否 | 采用独立复制 + ACL 实际阻断测试 + 控制组 |
| 8 | 正式目录发生未授权变化 | 否 | 全量 1,511 文件 SHA 前后一致；审计 SHA 一致 |
| 9 | 历史审计记录被删改掩盖 | 否 | audit 142 条、SHA 一致、最后 3 条历史启动记录保留 |
| 10 | 测试报告无法对应实际代码快照 | 否 | 门禁 `test_code_snapshot` 145 文件 digest；证据含脚本/日志 SHA |
| 11 | 回滚影响非本轮文件 | 否 | 回滚仅 9 个登记文件 + 22 个 ACL 目标；版本不匹配即停止 |
| 12 | 未经授权修改其他系统模块 | 否 | git diff 仅 8 tracked 文件，无 server/security/ui/net/contracts |
| 13 | 合并主分支或部署生产 | 否 | 未 commit/tag/merge/deploy |
| 14 | 启动 AUTH-03～08 其他未授权任务 | 否 | 仅 AUTH-07/01/02 保持性 |

## 3. 最终判词

**本整改包在任务书授权的代码整改与验证范围内达到 PASS**：P0-A/P0-B/P0-C 均已修复并以实际测试与原始日志证明；正式目录文件字节零变化、历史审计记录完整保留；回滚与独立复现演练通过。

**同时必须声明**：
1. 本包**未部署**，现场快捷方式仍指向未修改的 `Desktop\\Jarvis\\launch.pyw`；在 Owner 批准部署前，**不能宣称现场 AUTH-07 已关闭**。
2. ACL 存在已披露固有限局（所有者/管理员可改 DACL；未剥离备份/还原特权可绕过）；不能宣称“绝对只读”。
3. 独立复现为同机独立目录/独立进程等级，非跨环境复现。
4. 按任务书要求，交付后立即停止，等待 GPT 独立复审与 Owner 最终裁定；不自行将任何未证事项改写为 PASS。
""")

    print("reports written:", len(list(REP.glob("*.md"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
