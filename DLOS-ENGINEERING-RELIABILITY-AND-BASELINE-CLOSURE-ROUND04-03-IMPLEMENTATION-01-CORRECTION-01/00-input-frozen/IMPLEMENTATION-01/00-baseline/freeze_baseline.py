"""阶段 0：冻结基线身份、正式目录指纹并生成独立整改副本（只读源仓库）。"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ACTIVE = Path(r"C:\Users\SHAONVDEMENG\Desktop\Jarvis")
ROUND03 = Path(r"C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03")
PROD = Path(r"E:\Jarvis")
REMED = BASE / "01-remediation"
EXPECTED_HEAD = "e0171d8d45b189ed1034cab2a69570ecee786b44"
EXPECTED_TAG_COMMIT = "6be35dc0552ed5daf01a59b7eec2023b00fc3d7f"
EXPECTED_R03_ZIP = "4cbbc0c1952e72f6da46c76b8dbf65ae644e4b2a3db2873e68cb12b2858ff5de"
FORMAL_SUBDIRS = ("data", "browser-profile", "runtime")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=str(ACTIVE), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"git {args} failed: {r.stderr}")
    return r.stdout.strip()


def hash_tree(root: Path) -> dict:
    files = {}
    for dirpath, _dirs, names in os.walk(root):
        for name in sorted(names):
            p = Path(dirpath) / name
            try:
                rel = p.relative_to(root).as_posix()
                st = p.stat()
                files[rel] = {"bytes": st.st_size, "sha256": sha256_file(p),
                              "mtime_ns": st.st_mtime_ns}
            except OSError as e:
                files[p.relative_to(root).as_posix()] = {"error": str(e)}
    return {"root": str(root), "file_count": len(files),
            "total_bytes": sum(v.get("bytes", 0) for v in files.values()),
            "files": dict(sorted(files.items()))}


def main():
    # 1. ROUND04-03 frozen package identity
    r03_zip = ROUND03 / "PACKAGE.zip"
    r03_ext = json.loads((ROUND03 / "EXTERNAL-PACKAGE-IDENTITY.json").read_text(encoding="utf-8"))
    assert r03_zip.stat().st_size == r03_ext["archive_size_bytes"]
    assert sha256_file(r03_zip) == EXPECTED_R03_ZIP == r03_ext["archive_sha256"]

    # 2. Git identity & workspace status
    head = git("rev-parse", "HEAD")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    tag_commit = git("rev-parse", "v0.35.8^{commit}")
    version = re_version = None
    init_txt = (ACTIVE / "jarvis/__init__.py").read_text(encoding="utf-8")
    for line in init_txt.splitlines():
        if line.startswith("__version__"):
            version = line.split("=", 1)[1].strip().strip('"').strip("'")
    status = git("status", "--porcelain=v1")
    diff = git("diff", "--numstat")
    staged = git("diff", "--cached", "--numstat")
    assert head == EXPECTED_HEAD and branch == "master" and tag_commit == EXPECTED_TAG_COMMIT
    assert version == "0.35.8" and diff == "" and staged == ""

    # 3. Formal directory fingerprints (before any work)
    formal_before = {name: hash_tree(PROD / name) for name in FORMAL_SUBDIRS}
    (BASE / "00-baseline/formal-directories-before.json").write_text(
        json.dumps(formal_before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # 4. Build isolated working copy from git archive HEAD (LF blobs, exact HEAD)
    REMED.mkdir(parents=True, exist_ok=True)
    assert list(REMED.iterdir()) == [], "01-remediation must be empty before freeze"
    tar_bytes = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=str(ACTIVE),
                               capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for member in tf.getmembers():
            if member.isdir():
                continue
            target = REMED / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(member)
            if src is None:
                continue
            target.write_bytes(src.read())
    # Copy required untracked gate script verbatim
    gate_src = ACTIVE / ".uishot/gate_on_verify.py"
    gate_dst = REMED / ".uishot/gate_on_verify.py"
    gate_dst.parent.mkdir(parents=True, exist_ok=True)
    gate_dst.write_bytes(gate_src.read_bytes())

    remed_files = {}
    for p in sorted(REMED.rglob("*")):
        if p.is_file():
            remed_files[p.relative_to(REMED).as_posix()] = {
                "bytes": p.stat().st_size, "sha256": sha256_file(p)}
    baseline = {
        "schema": "dlos.round04-03.implementation-01.baseline.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "owner_authorizations": ["AUTH-07", "AUTH-01", "AUTH-02"],
        "execution_order": "AUTH-07 -> AUTH-01 -> AUTH-02 -> integrated-regression -> review",
        "round03_frozen_package": {
            "path": str(ROUND03), "zip": str(r03_zip),
            "size_bytes": r03_zip.stat().st_size, "sha256": EXPECTED_R03_ZIP,
            "manifest_entries": json.loads((ROUND03 / "MANIFEST").read_text(encoding="utf-8"))["entry_count"],
        },
        "active_workspace": {
            "path": str(ACTIVE), "head": head, "branch": branch, "version": version,
            "tag": "v0.35.8", "tag_commit": tag_commit,
            "head_eq_tag_commit": head == tag_commit,
            "tracked_diff_bytes": 0, "staged_diff_bytes": 0,
            "untracked_entries": len([l for l in status.splitlines() if l.startswith("??")]),
            "unmodified": True,
        },
        "path_relationship": {
            "active_workspace": str(ACTIVE),
            "remediation_workspace": str(REMED),
            "same_path": ACTIVE.resolve() == REMED.resolve(),
            "remediation_inside_active": REMED.resolve().is_relative_to(ACTIVE.resolve()),
            "active_inside_remediation": ACTIVE.resolve().is_relative_to(REMED.resolve()),
            "formal_root": str(PROD),
            "formal_data": str(PROD / "data"),
            "formal_browser_profile": str(PROD / "browser-profile"),
            "isolation_proven": REMED.resolve() != ACTIVE.resolve()
                                and not REMED.resolve().is_relative_to(ACTIVE.resolve())
                                and not ACTIVE.resolve().is_relative_to(REMED.resolve()),
        },
        "remediation_copy": {
            "method": "git archive HEAD -> tar extract (exact HEAD blobs, LF) + verbatim .uishot/gate_on_verify.py",
            "gate_source_sha256": sha256_file(gate_src),
            "gate_copy_sha256": sha256_file(gate_dst),
            "file_count": len(remed_files),
            "files": remed_files,
        },
        "formal_directories_before": {
            k: {"file_count": v["file_count"], "total_bytes": v["total_bytes"]}
            for k, v in formal_before.items()},
    }
    (BASE / "00-baseline/baseline-identity-freeze.json").write_text(
        json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"head": head, "branch": branch, "version": version,
                      "tag_commit": tag_commit, "remed_files": len(remed_files),
                      "formal_data_files": formal_before["data"]["file_count"],
                      "formal_profile_files": formal_before["browser-profile"]["file_count"],
                      "formal_runtime_files": formal_before["runtime"]["file_count"],
                      "isolation_proven": baseline["path_relationship"]["isolation_proven"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
