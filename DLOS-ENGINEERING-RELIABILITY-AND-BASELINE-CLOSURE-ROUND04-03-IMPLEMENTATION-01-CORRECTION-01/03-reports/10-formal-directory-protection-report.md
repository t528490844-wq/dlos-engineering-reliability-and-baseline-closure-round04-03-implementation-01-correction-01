# 10 · 正式目录保护报告

## 1. 全量文件指纹（WP00 基线 vs 收口终验）

- 基线（`05-evidence/formal-root-before.json`，2027-01-01T03:23:38Z）：1511 文件 / 9465126632 B。
- 终验（`05-evidence/formal-root-after.json`，2027-01-01T03:57:24Z）：1511 文件 / 9465126632 B。
- 逐文件 SHA-256 比对（`wp05-formal-protection-final.json`）：
  - changed = 0；added = 0；removed = 0；
  - `files_identical=True`，`all_ok=True`。

> 说明：本轮对正式 `models`/`runtime` 的 22 个对象修改了安全描述符（DACL），不改变文件字节，因此文件大小与 SHA-256 全量指纹保持完全一致；ACL 变更单独由 `wp02-acl-applied.json`、回滚备份与终验 `acl_all_match_applied=True` 记录与核验。

## 2. 历史审计记录保护

- `E:\Jarvis\data\audit.jsonl`：142 条记录，SHA-256 `8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970` 与基线一致（`preserved_unchanged=True`）。
- 最后 3 条历史启动记录（IMPLEMENTATION-01 已记录）完整保留、未删除/重写/归并/掩盖：
  - `{'ts': '2026-12-31T21:36:08', 'request': '启动', 'action': 'features', 'status': 'verified'}`
  - `{'ts': '2026-12-31T21:36:14', 'request': '启动', 'action': 'features', 'status': 'verified'}`
  - `{'ts': '2026-12-31T21:37:37', 'request': '启动', 'action': 'features', 'status': 'verified'}`
- 本轮所有测试均未写入正式审计；测试根审计写入仅发生在各自测试根 `data/audit.jsonl`。

## 3. 正式目录 ACL 状态

- 已施加目标 22 个（`wp02-acl-applied.json`），终验复核 `acl_targets_checked=22`，`acl_all_match_applied=True`，mismatches=0。
- 继承关系：`models` 目录 Deny `(D;OICI;...)` 继承到模型文件（SDDL 中 `(D;ID;...)`）；`runtime` 目录 `0x10040` 非继承 + 20 个 runtime 文件显式 `0x10006`。
- 回滚备份：`04-rollback/acl-backup/formal-acl-before.json`（64 目标原始 SDDL）；回滚/重施加演练见 14 号报告。

## 4. 各阶段正式目录复核

- WP01 W-12：`formal_unchanged=True`（audit sha/data/logs 一致）。
- WP02 轻量复核：`wp02-formal-light-after.json` all_ok=True。
- WP03：前后全量快照一致。
- WP04：综合回归前后轻量快照一致。
- 终验：全量 1,511 文件 SHA 一致。
