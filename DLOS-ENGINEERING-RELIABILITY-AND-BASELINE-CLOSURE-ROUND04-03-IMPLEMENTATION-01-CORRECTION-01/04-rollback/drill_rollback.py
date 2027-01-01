# -*- coding: utf-8 -*-
"""回滚演练：代码回滚（隔离副本 + 版本不匹配负向测试）与 ACL 回滚→重施加。

不触碰正式目录文件字节；ACL 演练为真实回滚并重新施加防护（已备份 SDDL）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
REMED = WS / "01-remediation"
EVID = WS / "05-evidence"
LOGS = WS / "06-logs"
PY = sys.executable
DRILL = Path(r"E:\DLOS-CORR01-ROLLBACK-DRILL")
DRILL_BAD = Path(r"E:\DLOS-CORR01-ROLLBACK-DRILL-BAD")

sys.path.insert(0, str(REMED))
sys.path.insert(0, str(EVID))
from jarvis.isolation import disable_elevated_file_privileges, remove_isolated_tree  # noqa: E402


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(p: Path) -> None:
    if p.exists():
        try:
            remove_isolated_tree(p, test_root="E:\\", required_prefix="DLOS-CORR01-ROLLBACK-DRILL")
        except Exception:
            pass
    for _ in range(10):
        if not p.exists():
            break
        time.sleep(0.2)


def run(args: list[str]) -> tuple[int, str]:
    r = subprocess.run([PY, "-X", "utf8", *args], cwd=str(WS), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    manifest = json.loads((WS / "04-rollback" / "change-manifest.json").read_text(encoding="utf-8"))
    ev: dict = {"schema": "dlos.corr01.rollback-drill.v1", "captured_utc": utcnow(),
                "code_drill": {}, "code_mismatch_drill": {}, "acl_drill": {}, "all_ok": False}
    clean(DRILL); clean(DRILL_BAD)

    # ---------- 代码回滚演练（隔离副本，不触碰 01-remediation 本身） ----------
    for ent in manifest["files"]:
        rel = ent["path"]
        dst = DRILL / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REMED / rel, dst)
    rc, out = run(["04-rollback/rollback_code.py", "--target", str(DRILL),
                   "--log", str(LOGS / "rollback-code-drill.log")])
    restored = []
    for ent in manifest["files"]:
        rel = ent["path"]
        cur = sha256_file(DRILL / rel) if (DRILL / rel).exists() else None
        restored.append({"path": rel, "restored_sha256": cur,
                         "expected_before": ent["before_sha256"], "ok": cur == ent["before_sha256"]})
    code_ok = rc == 0 and all(x["ok"] for x in restored)
    ev["code_drill"] = {"rc": rc, "output_tail": out.splitlines()[-4:],
                        "files": restored, "ok": code_ok}

    # ---------- 版本不匹配负向演练：任一文件被改动则停止且不修改任何文件 ----------
    for ent in manifest["files"]:
        rel = ent["path"]
        dst = DRILL_BAD / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REMED / rel, dst)
    tamper = DRILL_BAD / manifest["files"][0]["path"]
    tamper.write_text(tamper.read_text(encoding="utf-8") + "\n# tampered for negative drill\n",
                      encoding="utf-8")
    tamper_sha = sha256_file(tamper)
    other_before = {ent["path"]: sha256_file(DRILL_BAD / ent["path"]) for ent in manifest["files"][1:]}
    rc2, out2 = run(["04-rollback/rollback_code.py", "--target", str(DRILL_BAD),
                     "--log", str(LOGS / "rollback-code-mismatch-drill.log")])
    other_after = {ent["path"]: sha256_file(DRILL_BAD / ent["path"]) for ent in manifest["files"][1:]}
    mismatch_ok = (rc2 == 2 and "版本不匹配" in out2 and sha256_file(tamper) == tamper_sha
                   and other_before == other_after)
    ev["code_mismatch_drill"] = {"rc": rc2, "output_tail": out2.splitlines()[-3:],
                                 "tampered_file_untouched": sha256_file(tamper) == tamper_sha,
                                 "other_files_untouched": other_before == other_after,
                                 "ok": mismatch_ok}
    clean(DRILL); clean(DRILL_BAD)

    # ---------- ACL 回滚 → 重施加 演练 ----------
    formal_audit = Path(r"E:\Jarvis\data\audit.jsonl")
    audit_sha_before = sha256_file(formal_audit)
    rc_rb, out_rb = run(["04-rollback/rollback_acl.py",
                         "--out", str(EVID / "rollback-acl-restored.json"),
                         "--log", str(LOGS / "rollback-acl-restore.log")])
    rb = json.loads((EVID / "rollback-acl-restored.json").read_text(encoding="utf-8"))
    rc_ap, out_ap = run(["04-rollback/apply_acl.py",
                         "--out", str(EVID / "rollback-acl-reapplied.json")])
    ap = json.loads((EVID / "rollback-acl-reapplied.json").read_text(encoding="utf-8"))

    # 重新施加后探测正式模型写保护
    import ctypes
    from ctypes import wintypes
    drop = disable_elevated_file_privileges()
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    model = r"E:\Jarvis\models\Qwen3-8B-Q4_K_M.gguf"
    h = k32.CreateFileW(model, 0x40000000, 7, None, 3, 0x80, None)
    winerr = 0 if h not in (None, wintypes.HANDLE(-1).value) else ctypes.get_last_error()
    if h not in (None, wintypes.HANDLE(-1).value):
        k32.CloseHandle(h)
    audit_sha_after = sha256_file(formal_audit)
    acl_ok = (rc_rb == 0 and rb["ok"] and rc_ap == 0 and ap["ok"] and winerr == 5
              and audit_sha_after == audit_sha_before)
    ev["acl_drill"] = {
        "rollback_rc": rc_rb, "rollback_ok": rb["ok"], "rollback_targets": len(rb["targets"]),
        "apply_rc": rc_ap, "apply_ok": ap["ok"], "apply_targets": len(ap["targets"]),
        "post_reapply_model_write_open_winerror": winerr,
        "formal_audit_unchanged": audit_sha_after == audit_sha_before,
        "ok": acl_ok,
    }
    ev["all_ok"] = code_ok and mismatch_ok and acl_ok
    (EVID / "rollback-drill.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    print(f"code_drill={code_ok} mismatch_drill={mismatch_ok} acl_drill={acl_ok} all_ok={ev['all_ok']}")
    return 0 if ev["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
