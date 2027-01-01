# -*- coding: utf-8 -*-
"""生成 04-rollback/change-manifest.json：对比冻结输入与当前 01-remediation 的逐文件差异。"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
PRIOR = WS / "00-input-frozen" / "IMPLEMENTATION-01" / "01-remediation"
CURR = WS / "01-remediation"
OUT = WS / "04-rollback" / "change-manifest.json"
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}
EXCLUDE_SUFFIX = {".pyc", ".pyo"}


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(root: Path) -> dict[str, dict]:
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            if Path(fn).suffix.lower() in EXCLUDE_SUFFIX:
                continue
            q = Path(dirpath) / fn
            rel = q.relative_to(root).as_posix()
            out[rel] = {"bytes": q.stat().st_size, "sha256": sha256_file(q)}
    return out


def main() -> int:
    prior = scan(PRIOR)
    curr = scan(CURR)
    modified, added, deleted = [], [], []
    for rel in sorted(set(prior) | set(curr)):
        if rel in prior and rel in curr:
            if prior[rel]["sha256"] != curr[rel]["sha256"]:
                modified.append({
                    "path": rel, "change": "modified",
                    "before_sha256": prior[rel]["sha256"], "before_bytes": prior[rel]["bytes"],
                    "after_sha256": curr[rel]["sha256"], "after_bytes": curr[rel]["bytes"],
                })
        elif rel in curr:
            added.append({
                "path": rel, "change": "added",
                "before_sha256": None, "before_bytes": 0,
                "after_sha256": curr[rel]["sha256"], "after_bytes": curr[rel]["bytes"],
            })
        else:
            deleted.append({"path": rel, "change": "deleted",
                            "before_sha256": prior[rel]["sha256"], "before_bytes": prior[rel]["bytes"],
                            "after_sha256": None, "after_bytes": 0})
    manifest = {
        "schema": "dlos.corr01.change-manifest.v1",
        "captured_utc": utcnow(),
        "prior_root": str(PRIOR),
        "current_root": str(CURR),
        "exclude": {"dirs": sorted(EXCLUDE_DIRS), "suffixes": sorted(EXCLUDE_SUFFIX),
                    "note": ".git 元数据与 __pycache__ 字节码不计入代码变更清单"},
        "counts": {"modified": len(modified), "added": len(added), "deleted": len(deleted)},
        "files": modified + added + deleted,
    }
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"modified={len(modified)} added={len(added)} deleted={len(deleted)}")
    for f in modified + added + deleted:
        print(f"  {f['change']:8s} {f['path']}  {str(f['before_sha256'])[:12]} -> {str(f['after_sha256'])[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
