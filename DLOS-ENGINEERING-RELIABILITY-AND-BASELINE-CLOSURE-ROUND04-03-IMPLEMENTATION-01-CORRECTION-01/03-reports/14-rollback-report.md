# 14 · 回滚与变更控制报告

变更清单：`04-rollback/change-manifest.json`（相对冻结输入：modified=9，added=0，deleted=0）。
回滚脚本：`04-rollback/rollback_code.py`（代码）、`04-rollback/rollback_acl.py`（ACL 恢复）、`04-rollback/apply_acl.py`（ACL 重施加）、`04-rollback/drill_rollback.py`（演练）。
演练证据：`05-evidence/rollback-drill.json`，日志：`06-logs/rollback-code-drill.log`、`rollback-code-mismatch-drill.log`、`rollback-acl-restore.log`。

## 1. 代码回滚演练（隔离副本 `E:\DLOS-CORR01-ROLLBACK-DRILL`）

- 仅复制 9 个登记文件到演练目录，执行 `rollback_code.py --target ...`：rc=0，9/9 文件恢复为冻结输入哈希（`before_sha256`），`ok=True`。
- 安全约束：仅处理清单登记文件；目标必须在 `--target` 内且无重解析点、非正式目录；回滚前校验当前 SHA == 清单 `after_sha256`（版本不匹配立即停止）；回滚后复核 SHA == `before_sha256`；不使用宽泛递归删除。

## 2. 版本不匹配负向演练

- 篡改演练副本中首个文件后执行回滚：rc=2，错误“版本不匹配，停止回滚”；被篡改文件未变（`tampered_file_untouched=True`），其余文件均未变（`other_files_untouched=True`），`ok=True`。

## 3. ACL 回滚 → 重施加演练（真实执行）

- 回滚：`rollback_acl.py` 将 22 个目标恢复为 `formal-acl-before.json` 的原始 SDDL，rc=0，targets=22，`ok=True`（`05-evidence/rollback-acl-restored.json`）。
- 重施加：`apply_acl.py` 重新施加 22 个目标 Deny ACE，rc=0，targets=22，`ok=True`（`05-evidence/rollback-acl-reapplied.json`）。
- 重施加后探测正式模型写打开：winerror=5（恢复保护）；正式审计 SHA 未变（`formal_audit_unchanged=True`）。
- 演练总结果：`all_ok=True`。

## 4. 回滚限制

- 回滚脚本不触碰正式生产目录文件，不触碰其他工作区；ACL 回滚仅操作 22 个登记目标。
- 若需整体回滚本包，可对 `01-remediation` 执行 `rollback_code.py`（默认 target 即 `01-remediation`），对正式 ACL 执行 `rollback_acl.py`。
