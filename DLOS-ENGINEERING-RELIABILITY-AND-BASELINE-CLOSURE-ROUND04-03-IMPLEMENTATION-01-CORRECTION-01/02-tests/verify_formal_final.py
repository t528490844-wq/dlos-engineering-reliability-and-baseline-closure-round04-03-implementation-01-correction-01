# -*- coding: utf-8 -*-
"""收口：重算 E:\\Jarvis 全量文件指纹并与 WP00 基线逐文件比对；核对历史审计记录与 ACL 状态。"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
EVID = WS / "05-evidence"
FORMAL = Path(r"E:\Jarvis")
sys.path.insert(0, str(EVID))
import wp02_acl as acl  # noqa: E402


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    before = json.loads((EVID / "formal-root-before.json").read_text(encoding="utf-8"))
    files = {}
    for dirpath, _dn, fns in os.walk(FORMAL):
        for fn in fns:
            q = Path(dirpath) / fn
            rel = q.relative_to(FORMAL).as_posix()
            files[rel] = {"bytes": q.stat().st_size, "sha256": sha256_file(q)}
    after = {
        "schema": "dlos.corr01.formal-root-fingerprint.v1",
        "captured_utc": utcnow(),
        "root": str(FORMAL),
        "file_count": len(files),
        "total_bytes": sum(v["bytes"] for v in files.values()),
        "files": files,
    }
    (EVID / "formal-root-after.json").write_text(
        json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    added = sorted(set(files) - set(before["files"]))
    removed = sorted(set(before["files"]) - set(files))
    changed = sorted(k for k in set(files) & set(before["files"])
                     if files[k]["sha256"] != before["files"][k]["sha256"]
                     or files[k]["bytes"] != before["files"][k]["bytes"])

    # 历史审计记录（最后三条启动记录）
    audit = FORMAL / "data" / "audit.jsonl"
    lines = audit.read_text(encoding="utf-8").splitlines()
    last3 = [json.loads(x) for x in lines[-3:]]
    hist = [{"ts": r.get("ts"), "request": r.get("request"), "action": r.get("action"),
             "status": r.get("status")} for r in last3]

    # ACL 22 目标状态复核
    applied = json.loads((EVID / "wp02-acl-applied.json").read_text(encoding="utf-8"))
    acl_now = []
    for ent in applied["applied"]:
        cur = acl.get_dacl_sddl(ent["path"])
        acl_now.append({"path": ent["path"], "matches_applied": cur == ent["after"]})
    acl_ok = all(x["matches_applied"] for x in acl_now)

    rep = {
        "schema": "dlos.corr01.final-formal-protection.v1",
        "captured_utc": utcnow(),
        "formal_root": str(FORMAL),
        "before_file_count": before["file_count"],
        "before_total_bytes": before["total_bytes"],
        "after_file_count": after["file_count"],
        "after_total_bytes": after["total_bytes"],
        "added": added, "removed": removed, "changed": changed,
        "files_identical": (not added and not removed and not changed
                            and after["file_count"] == before["file_count"]
                            and after["total_bytes"] == before["total_bytes"]),
        "audit": {
            "sha256_before": before["files"]["data/audit.jsonl"]["sha256"],
            "sha256_after": files["data/audit.jsonl"]["sha256"],
            "record_count": len(lines),
            "last_three_historical_records": hist,
            "preserved_unchanged": (files["data/audit.jsonl"]["sha256"]
                                    == before["files"]["data/audit.jsonl"]["sha256"]),
        },
        "acl_targets_checked": len(acl_now),
        "acl_all_match_applied": acl_ok,
        "acl_mismatches": [x for x in acl_now if not x["matches_applied"]],
        "all_ok": (not added and not removed and not changed and acl_ok
                   and files["data/audit.jsonl"]["sha256"] == before["files"]["data/audit.jsonl"]["sha256"]),
    }
    (EVID / "wp05-formal-protection-final.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"formal files identical={rep['files_identical']} count={after['file_count']} "
          f"bytes={after['total_bytes']} changed={len(changed)} added={len(added)} removed={len(removed)}")
    print(f"audit preserved={rep['audit']['preserved_unchanged']} records={len(lines)} "
          f"last3={hist}")
    print(f"acl targets={len(acl_now)} all_match={acl_ok} all_ok={rep['all_ok']}")
    return 0 if rep["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
