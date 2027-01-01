# -*- coding: utf-8 -*-
"""WP00：冻结 IMPLEMENTATION-01 输入并创建独立整改工作区。

只读源：Desktop/...IMPLEMENTATION-01（不修改）。
输出：
  00-input-frozen/IMPLEMENTATION-01/   完整只读输入副本（文件置只读属性）
  00-input-frozen/input-manifest.json  逐文件清单与身份
  01-remediation/                      从输入副本复制出的整改工作副本（可写）
  05-evidence/formal-root-before.json  E:\Jarvis 全量文件指纹（基线）
  05-evidence/prior-git-state.json     前置交付与源仓库 Git 状态
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PRIOR = Path(r"C:\Users\SHAONVDEMENG\Desktop\DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01")
FROZEN = BASE / "00-input-frozen" / "IMPLEMENTATION-01"
REMED = BASE / "01-remediation"
EVID = BASE / "05-evidence"
FORMAL = Path(r"E:\Jarvis")
EXPECT_ZIP_SHA = "1380e6f30e43b30cff55d3269d064f683ba3adebef0e55baf550aa7df8255e98"
EXPECT_ZIP_BYTES = 412363
EXPECT_FILES = 985
EXPECT_BYTES = 1039955432


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hash_tree(root: Path) -> dict:
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            st = p.stat()
            files[rel] = {"bytes": st.st_size, "sha256": sha256(p)}
    return {
        "file_count": len(files),
        "total_bytes": sum(v["bytes"] for v in files.values()),
        "files": files,
    }


def git_state(repo: Path) -> dict:
    def run(*args):
        r = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return r.stdout.strip(), r.returncode
    head, _ = run("rev-parse", "HEAD")
    branch, _ = run("rev-parse", "--abbrev-ref", "HEAD")
    status, _ = run("status", "--porcelain=v1")
    diff_stat, _ = run("diff", "--numstat")
    staged, _ = run("diff", "--cached", "--numstat")
    untracked, _ = run("ls-files", "--others", "--exclude-standard")
    return {
        "head": head, "branch": branch,
        "status_line_count": len([x for x in status.splitlines() if x]),
        "status_sample": status.splitlines()[:15],
        "diff_numstat": diff_stat,
        "staged_numstat": staged,
        "untracked": [x for x in untracked.splitlines() if x],
    }


def main() -> int:
    # 1. 核验前置交付
    zip_p = PRIOR / "04-archive" / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01.zip"
    zip_sha = sha256(zip_p)
    zip_bytes = zip_p.stat().st_size
    all_files = [p for p in PRIOR.rglob("*") if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in all_files)
    checks = {
        "prior_zip_sha256": zip_sha, "prior_zip_bytes": zip_bytes,
        "prior_file_count": len(all_files), "prior_total_bytes": total_bytes,
        "zip_sha_ok": zip_sha == EXPECT_ZIP_SHA,
        "zip_bytes_ok": zip_bytes == EXPECT_ZIP_BYTES,
        "files_ok": len(all_files) == EXPECT_FILES,
        "bytes_ok": total_bytes == EXPECT_BYTES,
    }
    print("prior checks:", checks)
    assert all([checks["zip_sha_ok"], checks["zip_bytes_ok"], checks["files_ok"], checks["bytes_ok"]]), checks

    # 2. 只读输入副本
    if FROZEN.exists():
        shutil.rmtree(FROZEN)
    print("copying prior delivery to 00-input-frozen (read-only)...")
    shutil.copytree(PRIOR, FROZEN)
    # 逐文件置只读（不改变字节），并记录冻结清单
    frozen_manifest = hash_tree(FROZEN)
    for p in FROZEN.rglob("*"):
        if p.is_file():
            try:
                os.chmod(p, stat.S_IREAD)
            except OSError:
                pass
    frozen_manifest["readonly_attribute_set"] = True
    assert frozen_manifest["file_count"] == len(all_files), (frozen_manifest["file_count"], len(all_files))
    assert frozen_manifest["total_bytes"] == total_bytes
    (BASE / "00-input-frozen" / "input-manifest.json").write_text(
        json.dumps({
            "schema": "dlos.corr01.input-manifest.v1",
            "frozen_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source_path": str(PRIOR),
            "frozen_path": str(FROZEN),
            "checks": checks,
            "manifest": frozen_manifest,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("frozen files:", frozen_manifest["file_count"], "bytes:", frozen_manifest["total_bytes"])

    # 3. 整改工作副本（从输入副本复制后恢复可写）
    if any(REMED.iterdir()):
        print("01-remediation not empty; abort")
        return 1
    src_remed = FROZEN / "01-remediation"
    shutil.copytree(src_remed, REMED, dirs_exist_ok=True)
    for p in REMED.rglob("*"):
        if p.is_file():
            try:
                os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
    print("remediation copied, files:", sum(1 for p in REMED.rglob("*") if p.is_file()))

    # 4. 正式目录全量指纹（基线）
    print("hashing formal E:\\Jarvis ...")
    formal = hash_tree(FORMAL)
    EVID.mkdir(exist_ok=True)
    (EVID / "formal-root-before.json").write_text(
        json.dumps({
            "schema": "dlos.corr01.formal-root-fingerprint.v1",
            "captured_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "root": str(FORMAL),
            **formal,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("formal files:", formal["file_count"], "bytes:", formal["total_bytes"])

    # 5. Git 状态
    state = {
        "schema": "dlos.corr01.prior-git-state.v1",
        "captured_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prior_remediation": git_state(PRIOR / "01-remediation"),
        "active_source_repo": git_state(Path(r"C:\Users\SHAONVDEMENG\Desktop\Jarvis")),
        "remediation_copy": git_state(REMED),
    }
    (EVID / "prior-git-state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("git state saved; remediation head:", state["remediation_copy"]["head"],
          "source head:", state["active_source_repo"]["head"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
