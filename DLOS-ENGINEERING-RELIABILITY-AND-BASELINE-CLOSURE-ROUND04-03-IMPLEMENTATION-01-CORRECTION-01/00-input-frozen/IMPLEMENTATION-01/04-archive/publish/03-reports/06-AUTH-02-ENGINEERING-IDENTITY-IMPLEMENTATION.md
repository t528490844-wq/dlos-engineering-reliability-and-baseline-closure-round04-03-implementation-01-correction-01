# 06 · AUTH-02 实施报告：正式门禁工程身份头修复

- 授权：Owner 批准 AUTH-02（实施顺序第三，AUTH-01 通过后执行）
- 结论：**PASS**
- 测试：`02-tests/test_auth02_gate_identity.py` 10/10 PASS；结果 `evidence/auth02-test-results.json`
- 真实门禁运行：退出码 0，`通过 14 / 14`，日志 `02-tests/auth02-gate-run.log`，身份 JSON `evidence/gate-identity-run.json`
- 修改文件：`.uishot/gate_on_verify.py`（同时承载 AUTH-07 临时目录/数据目录隔离改动；该文件被 `.gitignore` 忽略，属 ignored-untracked）

## 一、问题（整改前）

- 原 `print_run_header()` 以 `FINAL_TAG = "v0.35.8"` 执行 `git rev-parse v0.35.8` 并把结果（`6be35dc…`）标为"代码 commit"，把历史 tag 指向的旧提交误报为当前被测代码身份；而实际 HEAD 为 `e0171d8…`，领先 tag 5 个提交。
- 未记录工作区干净状态、tracked/staged diff、未跟踪文件、版本字符串来源、实际测试代码快照、测试配置指纹、起止时间等。
- 身份采集若放在测试结束后重新执行，可能与实际执行时点代码不一致。

## 二、实现（`.uishot/gate_on_verify.py`）

### 1. 新增函数

| 函数 | 位置 | 作用 |
|---|---|---|
| `_git_in(root, *args)` | L39 | 在指定目录执行 git，返回 `(stdout, error)`；失败不抛异常，返回可读错误 |
| `_git(*args)` | L51 | 以 `ROOT` 调用 `_git_in`，失败返回 `<UNAVAILABLE: ...>` |
| `_sha256_file(p)` | L56 | 流式计算文件 SHA-256 |
| `code_snapshot(root)` | L64 | 扫描 `jarvis/`、`tests/`、`.uishot/` 下 `.py/.js/.css/.html` 及 `config.toml`、`app.py`、`launch.pyw`、`Jarvis.bat`；对 `rel:sha256` 行列表再取 SHA-256，返回 `file_count` 与 `digest_sha256` |
| `capture_engineering_identity(root, nearest_tag)` | L87 | **测试开始时一次性采集**全部身份字段；Git 不可用时字段标 `UNAVAILABLE(...)` 并记入 `unavailable_fields` |
| `print_identity(...)` | L163 | 打印身份头；补充 `test_config_identity`（隔离配置路径/SHA、模板配置路径/SHA、`require_auth`） |
| `finalize_identity(ident)` | L186 | 结束时仅补充 `end_time_local/utc` 与 `end_snapshot_match`（重新计算快照是否等于开始时快照），**不重新采集覆盖开始身份** |

### 2. 身份头字段（schema `dlos.gate.engineering-identity.v1`）

1. `start_time_local` / `start_time_utc`：测试开始时间（本地 + UTC）
2. `end_time_local` / `end_time_utc`：结束时补充
3. `git_head`：完整 40 位提交哈希（`git rev-parse HEAD`）
4. `branch`：分支名（`git rev-parse --abbrev-ref HEAD`）
5. `workspace_clean`：布尔；仅当 tracked/staged diff 为空**且**无未跟踪文件且 Git 可用时为 `true`；Git 不可用为 `UNAVAILABLE(git status)`
6. `tracked_diff_status` / `tracked_diff_sha256`：`clean` 或 `dirty(N lines)`（N 为 `git diff --numstat` 输出行数，即改动文件数）及 diff 摘要
7. `staged_diff_status`：`clean` / `dirty(N lines)` / `UNAVAILABLE`
8. `untracked_file_count` / `untracked_list_sha256` / `untracked_sample`：未跟踪（非忽略）文件数量、清单摘要、前 20 个样本
9. `untracked_ignored_count` / `untracked_ignored_sample`：被 `.gitignore` 忽略的未跟踪文件（如 `.uishot/gate_on_verify.py`）
10. `version_string` / `version_source_sha256`：版本字符串（`jarvis/__init__.py` `__version__`）及其来源文件 SHA
11. `nearest_tag` / `nearest_tag_commit`：最近相关 tag 及其**指向的提交**（`git rev-parse <tag>^{commit}`）
12. `tag_equals_head`：HEAD 是否等于 tag 指向提交
13. `head_commits_ahead_of_tag`：`git rev-list --count <tag>..HEAD`
14. `test_code_snapshot`：`{file_count, digest_sha256}` 实际被测代码快照
15. `test_config_identity`：隔离配置路径与 SHA、模板配置路径与 SHA、`require_auth`
16. `end_snapshot_match`：结束快照与开始快照是否一致
17. `unavailable_fields`：无法取得的信息及原因列表

### 3. 执行绑定

- `main()` 第一行 `ident = capture_engineering_identity(ROOT)`，在任何测试动作之前采集。
- `print_identity()` 在配置加载后打印身份头；若设置 `JARVIS_GATE_IDENTITY_OUT` 则写出 JSON（开始时先写一次，结束时仅补充结束字段后再写一次）。
- 结束 `finalize_identity(ident)`：仅补结束时间与快照一致性；返回值参与最终退出码（`ok == len(results) and snapshot_ok`）。
- 旧 `print_run_header()` 保留为历史函数但不再由 `main()` 调用。
- 14 个 `@case` 断言、`PASSWORD`、`FINAL_TAG` 均未改。

### 4. AUTH-07 相关改动（同一文件）

- 临时目录：`JARVIS_TEST_ROOT` 存在时建在 `<test_root>/tmp/jarvis-gateon-*`。
- `load_config(tmp, test_root=test_root, data_dir=(tmp/"data") if test_root else None)`：测试模式下每次运行使用本次 `mkdtemp` 下的独立数据目录，且位于测试根内；无测试根时保持原 `tmp/data` 行为。
- 开发配置 `config.toml` 未被修改：`require_auth = false` 保留（SHA `b1cddce6ee07cc8285b3d6910ad95b65800025b437cc3dc560022f94c9761a2f`）；隔离配置仅将 `[security] require_auth` 改为 `true`（SHA `b11067ac…c8c4`）。

## 三、当前 HEAD 与 tag 对照（真实门禁实测）

| 字段 | 实测值 |
|---|---|
| `git_head` | `e0171d8d45b189ed1034cab2a69570ecee786b44` |
| `branch` | `master` |
| `workspace_clean` | `false` |
| `tracked_diff_status` | `dirty(4 lines)`（app.py / jarvis/config.py / jarvis/entry.py / launch.pyw） |
| `staged_diff_status` | `clean` |
| `untracked_file_count` | `1`（`jarvis/isolation.py`） |
| `untracked_ignored_count` | `1`（`.uishot/gate_on_verify.py`） |
| `version_string` | `0.35.8` |
| `nearest_tag` | `v0.35.8` |
| `nearest_tag_commit` | `6be35dc0552ed5daf01a59b7eec2023b00fc3d7f` |
| `tag_equals_head` | `false` |
| `head_commits_ahead_of_tag` | `5` |
| `test_code_snapshot` | `files=145`, `digest_sha256=e188546a6714cc50b70cd2c4e62ee210924b1a198ea2c231267bf525193716f8`（最终版门禁脚本） |
| `test_config_identity.require_auth` | `true` |
| `test_config_identity.template_config_sha256` | `b1cddce6ee07cc8285b3d6910ad95b65800025b437cc3dc560022f94c9761a2f` |
| `test_config_identity.isolated_config_path` | `E:\DLOS-IMPL01-GATE-TEST\tmp\jarvis-gateon-m7s25nzn\config.toml` |
| `end_snapshot_match` | `true` |
| `start_time_utc` / `end_time_utc`（auth02 运行） | `2026-12-31T15:09:42Z` / `2026-12-31T15:10:15Z` |
| `unavailable_fields` | `[]` |

综合回归中的第二次真实门禁（`evidence/gate-identity-integrated.json`）：`15:12:06Z`–`15:12:37Z`，相同身份字段与快照摘要 `e188546a…716f8`，`end_snapshot_match=true`。

## 四、验证用例与结果（G-01～G-10）

| 用例 | 场景 | 结果 |
|---|---|---|
| G-01 | 临时干净 Git 仓库（含 tag `v0.35.8` 指向 HEAD）：`workspace_clean=true`、`tracked_diff_status=clean`、`untracked_file_count=0`、`tag_equals_head=true` | PASS |
| G-02 | 修改一个已跟踪文件：`workspace_clean=false`、`tracked_diff_status=dirty(1 lines)`、diff 摘要非空 | PASS |
| G-03 | 新增未跟踪文件 `untracked-note.txt`：`untracked_file_count=1`、样本包含该文件、清单摘要记录 | PASS |
| G-04 | 隔离整改副本：HEAD/分支/tag 指向/领先 5 提交/版本/脏状态/未跟踪 `jarvis/isolation.py` 全部正确 | PASS |
| G-05 | 非 Git 目录：`git_head`/`branch` 以 `UNAVAILABLE` 开头、`workspace_clean=UNAVAILABLE(git status)`、`unavailable_fields` 非空 | PASS |
| G-06 | `code_snapshot(REMED)` 独立复算与身份头摘要一致 | PASS |
| G-07 | `finalize_identity` 后 `end_time_utc` 非空、`end_snapshot_match=true`、开始身份字段未被改写 | PASS |
| G-08 | 真实运行门禁（隔离测试根 `E:\DLOS-IMPL01-GATE-TEST`）：退出码 0、日志含 `通过 14 / 14`、身份 JSON 字段/配置指纹/快照一致 | PASS |
| G-09 | 整改副本 `config.toml` 仍为 `require_auth = false`（未污染开发配置） | PASS |
| G-10 | 正式目录零漂移、`audit.jsonl` SHA 不变 | PASS |

## 五、中间失败与修复记录（如实披露）

1. 首次真实门禁（15:04Z）通过 14/14 后，为使 `workspace_clean` 也反映未跟踪文件，将 `clean` 判据改为同时要求 `untracked == 0`。
2. 重跑（15:08Z）门禁失败（6/14）：用例 01 报"新数据目录不应已建档"。根因是门禁在测试模式下 `load_config(tmp, test_root=test_root)` 仍把 `data` 解析为共享的 `E:\DLOS-IMPL01-GATE-TEST\data`，上一次运行已初始化建档。
3. 修复：测试模式下显式传入 `data_dir=tmp/"data"`（每次 `mkdtemp` 唯一且位于测试根内）。重跑（15:09Z）门禁 14/14、AUTH-02 套件 10/10 通过。
4. 该次失败日志随后续运行覆盖，未保留原始日志文件；失败现象、根因与修复在此如实登记，不将失败改写成 PASS。

## 六、验收证据

- `evidence/auth02-test-results.json`（10/10、`all_ok=true`、`gate_run.returncode=0`、`tests_in_gate=14`）。
- `evidence/gate-identity-run.json`（最终真实门禁身份 JSON，1,847 B）。
- `02-tests/auth02-gate-run.log`（4,237 B，含身份头、14 条 `[ok]`、`通过 14 / 14`、`身份收口：结束时间 2026-12-31T15:10:15Z，代码快照一致=True`、`已清理临时目录：...（存在=False）`）。
- 综合回归 `evidence/integrated-regression-results.json` 中 R-05/R-06 复核身份头与门禁接口兼容性。

## 七、边界与未覆盖项

- 身份头记录的是**门禁脚本运行时所在仓库**的 Git 与快照状态；在隔离副本中运行即反映副本状态（脏工作区、未跟踪 `jarvis/isolation.py`），这是预期行为。
- `tracked_diff_status` 的 `N lines` 为 `git diff --numstat` 输出行数（改动文件数），不是代码增删行数；增删行数见 `git diff --numstat`（3/1、80/13、8/7、68/9）。
- `code_snapshot` 仅覆盖指定后缀与根目录关键文件，不覆盖 `deliver/`、`tools/`、`assets/` 等非测试执行路径；范围在函数注释与报告写明，不夸大为全仓库快照。
- 未修改仓库内其他测试/门禁脚本的身份输出；未修改 `FINAL_TAG` 常量语义。
