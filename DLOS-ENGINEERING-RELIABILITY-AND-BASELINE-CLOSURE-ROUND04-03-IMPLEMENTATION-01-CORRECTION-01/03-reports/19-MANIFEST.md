# 19 · MANIFEST 说明

归档清单文件：`07-archive/MANIFEST.json`（schema `dlos.corr01.manifest.v1`）。

- 覆盖范围：工作区内除 `07-archive/` 自身与排除项（`.git` 元数据、`__pycache__`、`*.pyc`）外的全部交付文件，包括 `README.md`、`00-input-frozen/`、`01-remediation/`、`02-tests/`、`03-reports/`、`04-rollback/`、`05-evidence/`、`06-logs/`。
- 每个成员记录：相对路径、字节数、SHA-256、类别。
- 排除说明：`.git` 为 Git 元数据（非交付内容）；`__pycache__`/`*.pyc` 为解释器缓存。排除项在 `MANIFEST.json` 的 `exclusions` 字段中显式列出。
- 构建与核验脚本：`03-reports/build_archive.py`；核验结果：`05-evidence/archive-verification.json`（ZIP 成员、目录文件、MANIFEST、SHA256SUMS 四者一致）。
