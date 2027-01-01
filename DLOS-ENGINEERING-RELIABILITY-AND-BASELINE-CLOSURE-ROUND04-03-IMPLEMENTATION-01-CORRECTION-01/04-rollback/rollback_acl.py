# -*- coding: utf-8 -*-
"""ACL 回滚脚本：把本轮对 E:\\Jarvis 共享对象施加的 Deny ACE 恢复到操作前 SDDL。

只处理 05-evidence/wp02-acl-applied.json 中登记的 22 个目标；
备份来源 04-rollback/acl-backup/formal-acl-before.json；恢复后逐目标校验 SDDL == before。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WS / "05-evidence"))
sys.path.insert(0, str(WS / "01-remediation"))
import wp02_acl as acl  # noqa: E402
from jarvis.isolation import disable_elevated_file_privileges  # noqa: E402


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--applied", default=str(WS / "05-evidence" / "wp02-acl-applied.json"))
    ap.add_argument("--backup", default=str(WS / "04-rollback" / "acl-backup" / "formal-acl-before.json"))
    ap.add_argument("--log", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    drop = disable_elevated_file_privileges()
    applied = json.loads(Path(args.applied).read_text(encoding="utf-8"))
    backup = json.loads(Path(args.backup).read_text(encoding="utf-8"))
    rep = {"schema": "dlos.corr01.rollback-acl.v1", "started_utc": utcnow(),
           "privilege_drop": drop, "targets": [], "ok": False}
    lines = []
    for ent in applied["applied"]:
        p = ent["path"]
        if p not in backup["targets"]:
            rep["error"] = f"备份缺少目标：{p}"
            break
        before = backup["targets"][p]
        if isinstance(before, dict):
            before = before.get("sddl") or before.get("before")
        cur = acl.get_dacl_sddl(p)
        if cur != ent["after"]:
            rep["error"] = f"当前 SDDL 与已施加记录不一致，停止：{p}"
            break
        acl.set_dacl_sddl(p, before)
        now = acl.get_dacl_sddl(p)
        ok = now == before
        rep["targets"].append({"path": p, "before": before, "applied_sddl": ent["after"],
                               "restored_sddl": now, "ok": ok})
        lines.append(f"[rollback-acl] {p} ok={ok}")
        if not ok:
            rep["error"] = f"恢复后 SDDL 不匹配：{p}"
            break
    else:
        rep["ok"] = all(t["ok"] for t in rep["targets"]) and len(rep["targets"]) == len(applied["applied"])
    rep["finished_utc"] = utcnow()
    if args.out:
        Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.log:
        Path(args.log).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rollback_acl ok={rep['ok']} targets={len(rep['targets'])} error={rep.get('error','')}")
    return 0 if rep["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
