# -*- coding: utf-8 -*-
"""代码回滚脚本（仅处理 change-manifest.json 登记文件）。

安全约束：
  * 只触碰清单中登记的 9 个文件，绝不宽泛递归删除；
  * 目标路径必须位于 --target 目录内、路径链无重解析点、不得位于正式生产目录 E:\\Jarvis；
  * 回滚前校验当前文件 SHA-256 与清单 after_sha256 一致（版本不匹配立即停止，不做任何修改）；
  * 回滚后逐个校验 SHA-256 等于 before_sha256；
  * 支持 --dry-run 仅校验不写入。

用法：
  python -X utf8 04-rollback/rollback_code.py --target <目录> [--dry-run] [--log <日志>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WS / "01-remediation"))
from jarvis.isolation import find_reparse_components, is_within  # noqa: E402

FORMAL = Path(r"E:\Jarvis")
_k32 = None
try:
    import ctypes
    from ctypes import wintypes
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.DeleteFileW.argtypes = [wintypes.LPCWSTR]
    _k32.DeleteFileW.restype = wintypes.BOOL
except Exception:  # pragma: no cover
    pass


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=str(WS / "01-remediation"))
    ap.add_argument("--manifest", default=str(WS / "04-rollback" / "change-manifest.json"))
    ap.add_argument("--frozen", default=str(WS / "00-input-frozen" / "IMPLEMENTATION-01" / "01-remediation"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--log", default="")
    args = ap.parse_args(argv)

    target = Path(args.target).resolve()
    frozen = Path(args.frozen).resolve()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    report = {
        "schema": "dlos.corr01.rollback-code.v1",
        "started_utc": utcnow(),
        "target": str(target), "frozen": str(frozen),
        "dry_run": bool(args.dry_run), "files": [], "ok": False, "error": "",
    }
    lines: list[str] = []

    def log(s: str) -> None:
        lines.append(s)
        print(s)

    def finish(ok: bool, err: str = "") -> int:
        report["ok"] = ok
        report["error"] = err
        report["finished_utc"] = utcnow()
        if err:
            log(f"[rollback] ERROR: {err}")
        if args.log:
            Path(args.log).write_text("\n".join(lines) + "\n" + json.dumps(report, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
        return 0 if ok else 2

    if not target.is_dir():
        return finish(False, f"target 不存在或不是目录：{target}")
    if is_within(target, FORMAL) or target == FORMAL:
        return finish(False, f"拒绝回滚正式生产目录：{target}")
    if find_reparse_components(target):
        return finish(False, f"target 路径含重解析点：{target}")

    # 第一遍：全部校验（版本匹配 + 路径安全），任一失败不修改任何文件
    for ent in manifest["files"]:
        rel = ent["path"]
        dst = (target / rel).resolve()
        if not is_within(dst, target) or dst == target:
            return finish(False, f"清单路径越界：{rel}")
        if find_reparse_components(target / rel):
            return finish(False, f"清单路径含重解析点：{rel}")
        rec = {"path": rel, "change": ent["change"], "target": str(dst),
               "before_sha256": ent["before_sha256"], "after_sha256": ent["after_sha256"]}
        if ent["change"] == "modified":
            if not dst.is_file():
                return finish(False, f"目标文件缺失，版本不匹配：{rel}")
            cur = sha256_file(dst)
            rec["current_sha256"] = cur
            if cur != ent["after_sha256"]:
                return finish(False, f"版本不匹配，停止回滚：{rel} 当前={cur[:12]} 期望={str(ent['after_sha256'])[:12]}")
            src = frozen / rel
            if not src.is_file():
                return finish(False, f"冻结输入缺少文件：{rel}")
            rec["frozen_sha256"] = sha256_file(src)
            if rec["frozen_sha256"] != ent["before_sha256"]:
                return finish(False, f"冻结输入哈希与清单 before 不一致：{rel}")
        elif ent["change"] == "added":
            if dst.exists():
                rec["current_sha256"] = sha256_file(dst)
                if rec["current_sha256"] != ent["after_sha256"]:
                    return finish(False, f"新增文件版本不匹配，停止回滚：{rel}")
        elif ent["change"] == "deleted":
            if dst.exists():
                return finish(False, f"预期已删除文件仍存在，版本不匹配：{rel}")
        report["files"].append(rec)

    if args.dry_run:
        log(f"[dry-run] 校验通过：{len(report['files'])} 个文件，未做任何修改")
        return finish(True)

    # 第二遍：执行回滚
    for rec, ent in zip(report["files"], manifest["files"]):
        rel = ent["path"]
        dst = Path(rec["target"])
        if ent["change"] == "modified":
            src = frozen / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            after = sha256_file(dst)
            rec["restored_sha256"] = after
            if after != ent["before_sha256"]:
                return finish(False, f"回滚后哈希不匹配：{rel} {after[:12]}")
            log(f"[rollback] restored {rel}  {str(ent['after_sha256'])[:12]} -> {after[:12]}")
        elif ent["change"] == "added":
            if dst.exists():
                ok = bool(_k32.DeleteFileW(str(dst))) if _k32 else False
                if not ok and dst.exists():
                    return finish(False, f"删除新增文件失败：{rel}")
                rec["deleted"] = True
                log(f"[rollback] deleted added file {rel}")
        elif ent["change"] == "deleted":
            src = frozen / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            rec["restored_sha256"] = sha256_file(dst)
            log(f"[rollback] restored deleted file {rel}")

    # 第三遍：回滚后复核
    for rec, ent in zip(report["files"], manifest["files"]):
        dst = Path(rec["target"])
        if ent["change"] in ("modified", "deleted"):
            if not dst.is_file() or sha256_file(dst) != ent["before_sha256"]:
                return finish(False, f"回滚后复核失败：{ent['path']}")
        elif ent["change"] == "added":
            if dst.exists():
                return finish(False, f"回滚后新增文件仍存在：{ent['path']}")
    log(f"[rollback] 完成并复核通过：{len(report['files'])} 个文件已恢复到冻结输入版本")
    return finish(True)


if __name__ == "__main__":
    raise SystemExit(main())
