# -*- coding: utf-8 -*-
"""ACL 重新施加脚本（回滚演练后恢复防护；与 wp02_setup 施加的 22 个目标一致）。"""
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
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    drop = disable_elevated_file_privileges()
    applied = json.loads(Path(args.applied).read_text(encoding="utf-8"))
    rep = {"schema": "dlos.corr01.apply-acl.v1", "started_utc": utcnow(),
           "privilege_drop": drop, "targets": [], "ok": False}
    for ent in applied["applied"]:
        p = ent["path"]
        cur = acl.get_dacl_sddl(p)
        if cur == ent["before"]:
            acl.add_deny_ace(p, applied["sid"], int(str(ent["mask"]), 16) if isinstance(ent["mask"], str) else ent["mask"],
                             inherit=bool(ent["inherit"]))
        now = acl.get_dacl_sddl(p)
        ok = now == ent["after"]
        rep["targets"].append({"path": p, "sddl": now, "expected": ent["after"], "ok": ok})
        if not ok:
            rep["error"] = f"重新施加后 SDDL 与期望不一致：{p}"
            break
    else:
        rep["ok"] = all(t["ok"] for t in rep["targets"]) and len(rep["targets"]) == len(applied["applied"])
    rep["finished_utc"] = utcnow()
    if args.out:
        Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"apply_acl ok={rep['ok']} targets={len(rep['targets'])} error={rep.get('error','')}")
    return 0 if rep["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
