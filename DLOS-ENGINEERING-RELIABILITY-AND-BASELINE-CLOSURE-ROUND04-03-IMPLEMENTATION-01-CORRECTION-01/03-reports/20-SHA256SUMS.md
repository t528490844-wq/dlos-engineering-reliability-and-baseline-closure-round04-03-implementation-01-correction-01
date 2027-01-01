# 20 · SHA256SUMS 说明

校验和文件：`07-archive/SHA256SUMS.txt`（GNU sha256sum 格式：`<sha256>  <相对路径>`，LF、UTF-8 无 BOM）。

- 覆盖：`07-archive/MANIFEST.json` 以及 ZIP 内全部成员（不含 `SHA256SUMS.txt` 自身、ZIP 自身与 sidecar）。
- 外部身份链：`07-archive/DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01.zip.sha256.json`（sidecar）记录 ZIP 的 SHA-256、字节数、成员数，以及 `SHA256SUMS.txt` 与 `MANIFEST.json` 的 SHA-256。
- 独立解压复验：解压到独立目录后逐成员核对 SHA-256、MANIFEST 条目数/字节、SHA256SUMS 行数，结果写入 `05-evidence/archive-verification.json`。
