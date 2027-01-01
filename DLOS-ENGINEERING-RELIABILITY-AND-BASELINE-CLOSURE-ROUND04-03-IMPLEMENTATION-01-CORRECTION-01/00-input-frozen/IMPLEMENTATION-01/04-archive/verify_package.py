# -*- coding: utf-8 -*-
"""独立复核交付包：解压 ZIP → 成员/CRC → SHA256SUMS → MANIFEST → 内容一致性。"""
import hashlib
import json
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ARCH = Path(__file__).resolve().parent
ZIP_PATH = ARCH / "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01.zip"
SIDECAR = ARCH / "PACKAGE.zip.sha256"
IDENT = ARCH / "EXTERNAL-PACKAGE-IDENTITY.json"
REPORT = ARCH / "verification-report.json"

checks = []


def add(cid, ok, detail):
    checks.append({"id": cid, "ok": bool(ok), "detail": detail})
    print(f"[{'OK' if ok else 'FAIL'}] {cid} {detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)[:260]}")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    zsha = sha256(ZIP_PATH)
    side = SIDECAR.read_text(encoding="utf-8").split()[0]
    ident = json.loads(IDENT.read_text(encoding="utf-8"))
    add("V-01", zsha == side == ident["zip_sha256"] and ZIP_PATH.stat().st_size == ident["zip_bytes"],
        {"zip_bytes": ZIP_PATH.stat().st_size, "zip_sha256": zsha})

    with zipfile.ZipFile(ZIP_PATH) as zf:
        members = zf.namelist()
        dirs = [n for n in members if n.endswith("/")]
        bad = zf.testzip()
        dups = len(members) - len(set(members))
        unsafe = [n for n in members if n.startswith("/") or ".." in Path(n).parts or "\\" in n]
        extracted_bytes = sum(zi.file_size for zi in zf.infolist())
    add("V-02", bad is None and not dirs and dups == 0 and not unsafe,
        {"members": len(members), "dirs": len(dirs), "dups": dups, "unsafe": unsafe, "testzip": bad})
    add("V-03", len(members) == ident["members"] == ident["publish_files"]
        and extracted_bytes == ident["extracted_bytes"],
        {"members": len(members), "extracted_bytes": extracted_bytes})

    tmp = Path(tempfile.mkdtemp(prefix="impl01-verify-"))
    try:
        with zipfile.ZipFile(ZIP_PATH) as zf:
            zf.extractall(tmp)
        # V-04 SHA256SUMS
        lines = (tmp / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        bad_sums = []
        for ln in lines:
            h, rel = ln.split("  ", 1)
            p = tmp / rel
            if not p.is_file() or sha256(p) != h:
                bad_sums.append(rel)
        add("V-04", not bad_sums and len(lines) == len(members) - 2,
            {"lines": len(lines), "bad": bad_sums})
        # V-05 MANIFEST
        man = json.loads((tmp / "MANIFEST.json").read_text(encoding="utf-8"))
        entries = {e["path"]: e for e in man["files"]}
        bad_m = []
        for rel, e in entries.items():
            if rel == "MANIFEST.json":
                continue
            p = tmp / rel
            if not p.is_file() or p.stat().st_size != e["bytes"] or sha256(p) != e["sha256"]:
                bad_m.append(rel)
        self_e = entries.get("MANIFEST.json", {})
        add("V-05", not bad_m and len(entries) == len(members)
            and self_e.get("sha256") is None and self_e.get("self_reference") is True,
            {"entries": len(entries), "bad": bad_m, "self_entry": self_e})
        # V-06 解压文件全部在 MANIFEST 中
        actual = sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file())
        add("V-06", actual == sorted(entries.keys()),
            {"actual_files": len(actual), "manifest_entries": len(entries)})
        # V-07 17 份报告 + patch
        rep = sorted(p.name for p in (tmp / "03-reports").iterdir() if p.is_file())
        add("V-07", len([n for n in rep if n.endswith(".md")]) == 17
            and "08-MODIFIED-FILES-DIFF.patch" in rep,
            {"reports_md": len([n for n in rep if n.endswith(".md")]), "files": rep})
        # V-08 证据 all_ok
        ev = {}
        for n in ("auth07-test-results.json", "auth01-test-results.json", "auth02-test-results.json",
                  "integrated-regression-results.json", "rollback-verification.json"):
            d = json.loads((tmp / "evidence" / n).read_text(encoding="utf-8"))
            ev[n] = d.get("all_ok")
        add("V-08", all(v is True for v in ev.values()), ev)
        # V-09 无 BOM（文本类）
        bom = []
        for p in tmp.rglob("*"):
            if p.is_file() and p.suffix in (".md", ".json", ".txt", ".py", ".svg", ".patch", ".log"):
                b = p.read_bytes()
                if b.startswith(b"\xef\xbb\xbf"):
                    bom.append(p.relative_to(tmp).as_posix())
        add("V-09", not bom, {"bom_files": bom})
        # V-10 关键哈希
        key = {
            "00-baseline/remediated-final/app.py": "d20de40135479d62fa20738d4b044d56acab7fe6da97c8615a84b1ed05f4fff5",
            "00-baseline/remediated-final/jarvis/config.py": "3f9ba558d2c816a047e8b10b11e6c9f7ff885ca14b9aa8f0b11b1c0be2816c96",
            "00-baseline/remediated-final/jarvis/entry.py": "aa268788dd45078c3c2beaa4c8cad4df30cfe3312da0c140e1fdec1d9f6121f5",
            "00-baseline/remediated-final/launch.pyw": "35ac6c65144b484902a6414d09d4c531dba7a73e4433af259dcade1dae31687f",
            "00-baseline/remediated-final/jarvis/isolation.py": "da94d3d688dd2a42b80ca406c977311d3030374425e5de5275c3d2933311be09",
            "00-baseline/remediated-final/.uishot/gate_on_verify.py": "cb50e59b2120fb3138fd37bdc4dbd2e60b893ce8a72495c1e5fc06734a5742fc",
        }
        bad_k = [rel for rel, h in key.items() if sha256(tmp / rel) != h]
        add("V-10", not bad_k, {"bad": bad_k})
        # V-11 身份 JSON 与 sidecar 一致 & 无整包 SHA 泄漏进包内文件
        leaked = []
        for p in tmp.rglob("*"):
            if p.is_file() and p.name not in ("SHA256SUMS.txt",):
                try:
                    if zsha in p.read_text(encoding="utf-8", errors="ignore"):
                        leaked.append(p.relative_to(tmp).as_posix())
                except Exception:
                    pass
        add("V-11", not leaked, {"files_containing_zip_sha256": leaked})
        # V-12 报告 17 份与任务书条目对应
        expected = [
            "01-EXECUTIVE-SUMMARY.md", "02-BASELINE-IDENTITY-AND-FREEZE.md", "03-WORKSPACE-ISOLATION-PROOF.md",
            "04-AUTH-07-ISOLATION-IMPLEMENTATION.md", "05-AUTH-01-SINGLE-INSTANCE-IMPLEMENTATION.md",
            "06-AUTH-02-ENGINEERING-IDENTITY-IMPLEMENTATION.md", "07-MODIFIED-FILES-INVENTORY.md",
            "08-MODIFIED-FILES-DIFF.md", "09-TEST-PLAN-AND-RESULTS.md", "10-TEST-LOGS.md",
            "11-FORMAL-DIRECTORY-PROTECTION-PROOF.md", "12-ROLLBACK-PLAN-AND-VERIFICATION.md",
            "13-INTEGRATED-REGRESSION-REPORT.md", "14-RISKS-AND-OPEN-ISSUES.md",
            "15-SHA256-MANIFEST-NOTES.md", "16-REPRODUCIBLE-RUN-GUIDE.md",
            "17-OWNER-AUTHORIZATION-USAGE-LOG.md",
        ]
        missing = [n for n in expected if not (tmp / "03-reports" / n).is_file()]
        add("V-12", not missing, {"missing": missing})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    all_ok = all(c["ok"] for c in checks)
    out = {
        "schema": "dlos.round04-03.impl01.package-verification.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "zip_sha256": zsha,
        "zip_bytes": ZIP_PATH.stat().st_size,
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "all_ok": all_ok,
        "checks": checks,
    }
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"all_ok": all_ok, "passed": out["checks_passed"], "total": out["checks_total"]},
                     ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
