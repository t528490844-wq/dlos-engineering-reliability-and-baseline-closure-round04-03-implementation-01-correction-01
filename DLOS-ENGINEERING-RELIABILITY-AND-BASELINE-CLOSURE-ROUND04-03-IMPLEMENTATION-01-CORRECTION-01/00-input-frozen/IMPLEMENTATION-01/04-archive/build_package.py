# -*- coding: utf-8 -*-
"""构建 ROUND04-03-IMPLEMENTATION-01 交付包（发布集合 → SHA256SUMS → MANIFEST → ZIP → 外部 sidecar）。"""
import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ARCH = BASE / "04-archive"
PUB = ARCH / "publish"
ZIP_NAME = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01.zip"
ZIP_PATH = ARCH / ZIP_NAME


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def publish_sources():
    """返回 {包内相对路径: 源文件绝对路径}。"""
    m = {}
    m["README.md"] = BASE / "README.md"
    for rel in ("baseline-identity-freeze.json", "formal-directories-before.json", "freeze_baseline.py"):
        m[f"00-baseline/{rel}"] = BASE / "00-baseline" / rel
    for sub in ("originals", "remediated-final"):
        root = BASE / "00-baseline" / sub
        for p in sorted(root.rglob("*")):
            if p.is_file():
                m[f"00-baseline/{sub}/{p.relative_to(root).as_posix()}"] = p
    for rel in (
        "test_auth07_isolation.py", "test_auth01_single_instance.py", "test_auth02_gate_identity.py",
        "test_rollback.py", "test_integrated_regression.py",
        "auth07-live-startup.log", "auth07-live-env-startup.log", "auth02-gate-run.log",
        "integrated-gate-run.log", "auth07-formal-before.json", "auth07-formal-after.json",
        "auth07-historical-audit-protection.json",
        "test-root-auth01/logs/app.log", "test-root-auth01/logs/launch-run.log",
        "integrated-test-root/logs/app.log", "integrated-test-root/logs/launch-run.log",
    ):
        m[f"02-tests/{rel}"] = BASE / "02-tests" / rel
    for p in sorted((BASE / "03-reports").iterdir()):
        if p.is_file():
            m[f"03-reports/{p.name}"] = p
    for p in sorted((BASE / "evidence").iterdir()):
        if p.is_file() and p.suffix == ".json":
            m[f"evidence/{p.name}"] = p
    for p in sorted((BASE / "diagrams").iterdir()):
        if p.is_file() and p.suffix == ".svg":
            m[f"diagrams/{p.name}"] = p
    return m


def main():
    ARCH.mkdir(parents=True, exist_ok=True)
    if PUB.exists():
        shutil.rmtree(PUB)
    PUB.mkdir(parents=True)
    src = publish_sources()
    for rel, sp in src.items():
        if not sp.is_file():
            raise FileNotFoundError(sp)
        dp = PUB / rel
        dp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sp, dp)

    # 1. SHA256SUMS.txt（不含自身与 MANIFEST.json）
    files = sorted(rel for rel in src)
    lines = [f"{sha256(PUB / rel)}  {rel}" for rel in files]
    (PUB / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    # 2. MANIFEST.json（含 SHA256SUMS.txt；自身 sha256=null, self_reference=true）
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries = []
    for rel in files:
        p = PUB / rel
        entries.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)})
    ss = PUB / "SHA256SUMS.txt"
    entries.append({"path": "SHA256SUMS.txt", "bytes": ss.stat().st_size, "sha256": sha256(ss)})
    entries.append({"path": "MANIFEST.json", "bytes": None, "sha256": None, "self_reference": True})
    entries.sort(key=lambda x: x["path"])
    manifest = {
        "schema": "dlos.round04-03.impl01.package-manifest.v1",
        "package": "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01",
        "generated_utc": now,
        "authorization": ["AUTH-07", "AUTH-01", "AUTH-02"],
        "conclusion": "IMPLEMENTATION-01: PASS (limited to AUTH-07/AUTH-01/AUTH-02 implementation and verification; not Phase 2 overall PASS; no merge/deploy authorization)",
        "identity_chain": {
            "publish_files": len(entries) - 1,
            "sha256sums_excludes": ["SHA256SUMS.txt", "MANIFEST.json"],
            "manifest_includes_sha256sums": True,
            "manifest_self": {"sha256": None, "self_reference": True},
            "zip_sha256_location": "external sidecar (04-archive/PACKAGE.zip.sha256 and EXTERNAL-PACKAGE-IDENTITY.json)",
        },
        "files": entries,
    }
    (PUB / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8", newline="\n")

    # 3. ZIP（无目录项、确定性时间戳、按路径排序）
    all_rels = sorted(p.relative_to(PUB).as_posix() for p in PUB.rglob("*") if p.is_file())
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in all_rels:
            zi = zipfile.ZipInfo(rel, date_time=(2026, 12, 31, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, (PUB / rel).read_bytes())

    # 4. 外部 sidecar 与身份 JSON
    zsha = sha256(ZIP_PATH)
    (ARCH / "PACKAGE.zip.sha256").write_text(f"{zsha}  {ZIP_NAME}\n", encoding="utf-8", newline="\n")
    with zipfile.ZipFile(ZIP_PATH) as zf:
        members = zf.namelist()
        dirs = [n for n in members if n.endswith("/")]
        bad = zf.testzip()
        extracted_bytes = sum(zi.file_size for zi in zf.infolist())
    ident = {
        "schema": "dlos.round04-03.impl01.external-package-identity.v1",
        "generated_utc": now,
        "package": ZIP_NAME,
        "zip_path": str(ZIP_PATH),
        "zip_bytes": ZIP_PATH.stat().st_size,
        "zip_sha256": zsha,
        "members": len(members),
        "directory_entries": len(dirs),
        "testzip": bad,
        "extracted_bytes": extracted_bytes,
        "publish_files": len(all_rels),
        "publish_total_bytes": sum((PUB / r).stat().st_size for r in all_rels),
        "sha256sums_lines": len(lines),
        "manifest_entries": len(entries),
        "note": "整包 SHA-256 仅记录在包外 sidecar 与本文件；包内 MANIFEST 自身 sha256=null、self_reference=true。",
    }
    (ARCH / "EXTERNAL-PACKAGE-IDENTITY.json").write_text(
        json.dumps(ident, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(ident, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
