# 02 · 基线身份及冻结证明

## 一、冻结输入（只读，未改动）

| 对象 | 路径 | 大小 | SHA-256 / 身份 |
|---|---|---|---|
| ROUND04-03 设计包 ZIP | `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03\PACKAGE.zip` | 95,468 B | `4cbbc0c1952e72f6da46c76b8dbf65ae644e4b2a3db2873e68cb12b2858ff5de`（39 成员） |
| ROUND04-03 目录 | `C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03\` | — | 只读引用，未修改 |
| 开发活跃工作区 | `C:\Users\SHAONVDEMENG\Desktop\Jarvis` | — | `master @ e0171d8d45b189ed1034cab2a69570ecee786b44` |
| 正式数据根 | `E:\Jarvis` | — | 仅只读指纹对照 |

## 二、代码基线身份（整改前采集）

| 字段 | 值 |
|---|---|
| Git HEAD | `e0171d8d45b189ed1034cab2a69570ecee786b44` |
| 分支 | `master` |
| 版本字符串 | `0.35.8`（来源 `jarvis/__init__.py`，SHA `e015cdf78acbf6e3090258f48be2efe17b9790b549c7072c005fe3510df39333`） |
| 历史 tag | `v0.35.8` → `6be35dc0552ed5daf01a59b7eec2023b00fc3d7f` |
| HEAD 与 tag 关系 | `tag_equals_head = false`；HEAD 领先 tag **5** 个提交（含 `5420c76` 的 11 个 UI 文件修改） |
| tracked diff | 0 B |
| staged diff | 0 B |
| 未跟踪条目 | 5,172（源仓库 `git ls-files --others --exclude-standard` 计数，仅记录，不清理） |
| 说明 | 版本字符串与 tag **不得**当作当前 HEAD 的代码身份；实际被测试代码以 `test_code_snapshot` 摘要 + `git_head` 为准 |

## 三、基线冻结文件与结果

- 脚本：`00-baseline/freeze_baseline.py`
- 输出：`00-baseline/baseline-identity-freeze.json`
- 生成时间（UTC）：`2026-12-31T14:47:45Z`
- 冻结校验结果：
  - ROUND04-03 `PACKAGE.zip` 大小与 SHA 校验通过（95,468 B / `4cbbc0c1…`，39 成员）。
  - 源仓库 HEAD、分支、版本、tag、tracked/staged diff 与预期一致。
  - `01-remediation/` 创建前断言为空。
  - 以 `git archive --format=tar HEAD` 解压得到 **710 个文件**（精确 HEAD blob，LF），并逐字节复制 `.uishot/gate_on_verify.py` 原件。
  - 原件 SHA：`6330fcec66ab02c7c0b598de1d6fbfd017d5a5e1e08e8c592d5df5f08434f56a`（13,423 B）；副本 SHA 相同。
  - 路径关系：`isolation_proven = true`（`same_path=false`、`remediation_inside_active=false`、`active_inside_remediation=false`）。

## 四、正式目录初始指纹（`00-baseline/formal-directories-before.json`）

| 目录 | 文件数 | 总字节 | 关键对象 |
|---|---|---|---|
| `E:\Jarvis\data` | 25 | 12,581,797 | `audit.jsonl` 94,507 B / SHA `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970`；`audit.key` 300 B |
| `E:\Jarvis\browser-profile` | 1,416 | 331,096,829 | 逐文件 bytes + SHA-256 |
| `E:\Jarvis\runtime` | 21 | 64,582,933 | 逐文件 bytes + SHA-256 |
| **合计** | **1,462** | **408,261,559** | — |

快照规则：遍历目录下全部文件，记录相对路径、字节数、SHA-256（另含 mtime_ns 仅作辅助，不用于漂移判定）；目录项本身不计。

## 五、冻结完整性声明

- 活跃工作区 `Jarvis` 全程只读：未在其内创建、修改、删除任何文件；收尾复核 `git diff = 0 B`、`git diff --cached = 0 B`、HEAD 仍为 `e0171d8…`。
- ROUND04-03 设计包与 ROUND04-02 目录未写入。
- 所有整改只发生在独立工作区 `01-remediation/`（及其测试产物目录 `02-tests/`、`evidence/`）。
- 本包内 `00-baseline/originals/` 保存 5 个基线原件（4 个 tracked 文件 + 原门禁脚本），用于独立复核与回滚。
