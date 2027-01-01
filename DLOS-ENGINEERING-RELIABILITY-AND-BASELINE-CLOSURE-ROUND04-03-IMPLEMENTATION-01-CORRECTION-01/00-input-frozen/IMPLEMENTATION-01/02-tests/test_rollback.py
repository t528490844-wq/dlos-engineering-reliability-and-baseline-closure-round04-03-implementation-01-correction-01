"""回滚验证：在独立整改副本上执行反向回滚并前向恢复，记录逐文件指纹与 Git 状态。"""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
REMED = BASE / "01-remediation"
ACTIVE = Path(r"C:\Users\SHAONVDEMENG\Desktop\Jarvis")
ORIG = BASE / "00-baseline/originals"
FINAL_SNAP = BASE / "00-baseline/remediated-final"
TRACKED_FILES = ["app.py", "jarvis/config.py", "jarvis/entry.py", "launch.pyw"]
GATE_REL = ".uishot/gate_on_verify.py"
NEW_FILES = ["jarvis/isolation.py"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_state():
    r = subprocess.run(["git", "diff", "--numstat"], cwd=str(REMED), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    d = subprocess.run(["git", "diff", "--cached", "--numstat"], cwd=str(REMED), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return {"tracked_diff_lines": [l for l in r.stdout.splitlines() if l.strip()],
            "staged_diff_lines": [l for l in d.stdout.splitlines() if l.strip()]}


def fingerprints():
    out = {}
    for rel in TRACKED_FILES + [GATE_REL] + NEW_FILES:
        p = REMED / rel
        out[rel] = {"exists": p.is_file(), "bytes": p.stat().st_size if p.is_file() else None,
                    "sha256": sha256(p) if p.is_file() else None}
    return out


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    FINAL_SNAP.mkdir(parents=True, exist_ok=True)
    # 1. 保存基线原件（来自活跃仓库 HEAD blob 与原始 gate 脚本，只读）
    for rel in TRACKED_FILES:
        raw = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(ACTIVE), capture_output=True, check=True).stdout
        p = ORIG / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
    gate_orig = (ACTIVE / GATE_REL).read_bytes()
    (ORIG / GATE_REL).parent.mkdir(parents=True, exist_ok=True)
    (ORIG / GATE_REL).write_bytes(gate_orig)

    # 2. 保存最终（整改后）文件快照
    for rel in TRACKED_FILES + [GATE_REL] + NEW_FILES:
        src = REMED / rel
        dst = FINAL_SNAP / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())

    before = {"fingerprints": fingerprints(), "git": git_state()}
    steps = []

    def restore_from(root: Path, rel: str):
        (REMED / rel).parent.mkdir(parents=True, exist_ok=True)
        (REMED / rel).write_bytes((root / rel).read_bytes())

    # 3. 反向回滚：AUTH-02 -> AUTH-01 -> AUTH-07
    # AUTH-02：仅恢复门禁脚本到基线原件
    restore_from(ORIG, GATE_REL)
    steps.append({"step": "rollback_AUTH-02", "files": [GATE_REL],
                  "fingerprints": fingerprints(), "git": git_state()})

    # AUTH-01：恢复 launch.pyw 到基线原件（单独回滚 AUTH-01）
    restore_from(ORIG, "launch.pyw")
    steps.append({"step": "rollback_AUTH-01", "files": ["launch.pyw"],
                  "fingerprints": fingerprints(), "git": git_state()})

    # AUTH-07：恢复 config/entry/app 到基线并移除新增 isolation.py
    for rel in ("jarvis/config.py", "jarvis/entry.py", "app.py"):
        restore_from(ORIG, rel)
    iso_p = REMED / "jarvis/isolation.py"
    if iso_p.is_file():
        iso_p.unlink()
    steps.append({"step": "rollback_AUTH-07", "files": ["jarvis/config.py", "jarvis/entry.py",
                                                         "app.py", "jarvis/isolation.py(deleted)"],
                  "fingerprints": fingerprints(), "git": git_state()})

    baseline_check = {
        "git_diff_empty": len(steps[-1]["git"]["tracked_diff_lines"]) == 0,
        "git_staged_empty": len(steps[-1]["git"]["staged_diff_lines"]) == 0,
        "gate_equals_original": sha256(REMED / GATE_REL) == hashlib.sha256(gate_orig).hexdigest(),
        "isolation_removed": not (REMED / "jarvis/isolation.py").exists(),
        "tracked_match_head": all(
            sha256(REMED / rel) == sha256(ORIG / rel) for rel in TRACKED_FILES),
    }

    # 4. 前向恢复（恢复整改后状态）
    for rel in TRACKED_FILES + [GATE_REL] + NEW_FILES:
        restore_from(FINAL_SNAP, rel)
    after = {"fingerprints": fingerprints(), "git": git_state()}
    restore_ok = all(after["fingerprints"][k] == before["fingerprints"][k]
                     for k in before["fingerprints"]) and after["git"] == before["git"]

    all_ok = all(baseline_check.values()) and restore_ok
    out = {
        "schema": "dlos.round04-03.impl01.rollback-verification.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "rollback_order": ["AUTH-02", "AUTH-01", "AUTH-07"],
        "before": before,
        "steps": steps,
        "baseline_restored_exactly": baseline_check,
        "forward_restore_exact": restore_ok,
        "all_ok": all_ok,
        "note": "launch.pyw 同时承载 AUTH-07 与 AUTH-01 修改、gate_on_verify.py 同时承载 AUTH-07 与 AUTH-02 修改；因此单授权回滚按文件级恢复，完整回滚按 AUTH-02→AUTH-01→AUTH-07 逆序执行，已验证精确回到基线字节。",
    }
    (BASE / "evidence/rollback-verification.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"all_ok": all_ok, "baseline_restored": baseline_check,
                      "forward_restore_exact": restore_ok}, ensure_ascii=False, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
