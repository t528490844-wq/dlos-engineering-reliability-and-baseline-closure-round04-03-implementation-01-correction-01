# 15 · SHA-256 清单与身份链说明

## 一、文件

| 文件 | 位置 | 说明 |
|---|---|---|
| `SHA256SUMS.txt` | 包根 | 除自身与 `MANIFEST.json` 外全部发布文件的 `<sha256>  <相对路径>` 清单（UTF-8 / LF） |
| `MANIFEST.json` | 包根 | 全部发布文件（含 `SHA256SUMS.txt`）的机器可读清单；自身条目 `sha256=null`、`self_reference=true` |
| `PACKAGE.zip.sha256` | 包外 `04-archive/` | 整包 ZIP 的 SHA-256 sidecar（与包内文件分离，避免自引用） |
| `EXTERNAL-PACKAGE-IDENTITY.json` | 包外 `04-archive/` | 整包 ZIP 身份记录（文件名、大小、SHA-256、成员数、生成时间、验证结果） |

## 二、严格 DAG 身份链

```
发布文件（报告/证据/日志/脚本/基线副本）
   ↓ 逐文件 SHA-256
SHA256SUMS.txt（不含自身、不含 MANIFEST）
   ↓ 纳入清单
MANIFEST.json（含 SHA256SUMS.txt；自身 sha256=null, self_reference=true）
   ↓ 打包
PACKAGE.zip
   ↓ 整包 SHA-256（仅包外）
04-archive/PACKAGE.zip.sha256 + EXTERNAL-PACKAGE-IDENTITY.json
```

- 包内任何文件都不记录整包 ZIP 的 SHA-256，避免"哈希包含自身"的循环。
- `MANIFEST.json` 不记录自身哈希；其完整性由整包 ZIP 的 SHA-256 外部 sidecar 与解压后逐文件复核保证。
- 校验方式：
  ```bash
  cd <解压目录>
  sha256sum -c SHA256SUMS.txt
  sha256sum PACKAGE.zip  # 与包外 PACKAGE.zip.sha256 对照
  ```

## 三、覆盖范围

- 报告：`03-reports/` 下全部 17 份文档 + 差异补丁。
- 基线：`00-baseline/` 下冻结 JSON、脚本、5 个原件、6 个整改后最终文件。
- 测试：`02-tests/` 下 5 个测试脚本、4 份运行日志、2 份启动器日志、1 份历史审计保护记录、2 份正式目录前后快照、1 份辅助输出。
- 证据：`evidence/` 下 7 份 JSON + `INDEX.json`。
- 图示：`diagrams/` 下 3 份 SVG。
- 说明：`README.md`。
- 不包含：完整 990 MB 整改副本、测试根运行数据（`data/*.db` 等）、`E:\DLOS-IMPL01-GATE-TEST` 模型/运行时、包外 `04-archive/` 自身。
