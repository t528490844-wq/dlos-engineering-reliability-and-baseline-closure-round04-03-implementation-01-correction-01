# -*- coding: utf-8 -*-
"""生成证据索引、报告 17、MANIFEST、SHA256SUMS、ZIP、外部 sidecar，并独立解压复验。

顺序：
  1. 05-evidence/INDEX.json + 03-reports/17-evidence-index.md
  2. 07-archive/MANIFEST.json（覆盖 07-archive 之外的全部交付文件）
  3. 07-archive/SHA256SUMS.txt（MANIFEST.json + 全部成员，不含自身）
  4. 07-archive/<PACKAGE>.zip（MANIFEST + SHA256SUMS + 全部成员）
  5. sidecar <zip>.sha256.json
  6. 解压到 E:\\DLOS-CORR01-ZIPVERIFY 逐件复验，写 05-evidence/archive-verification.json（归档后产物，列入 MANIFEST exclusions）
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
EVID = WS / "05-evidence"
LOGS = WS / "06-logs"
REP = WS / "03-reports"
ARCH = WS / "07-archive"
PACKAGE = "DLOS-ENGINEERING-RELIABILITY-AND-BASELINE-CLOSURE-ROUND04-03-IMPLEMENTATION-01-CORRECTION-01"
ZIP_PATH = ARCH / f"{PACKAGE}.zip"
SIDECAR = ARCH / f"{PACKAGE}.zip.sha256.json"
VERIFY_DIR = Path(r"E:\DLOS-CORR01-ZIPVERIFY")
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache"}
EXCLUDE_SUFFIX = {".pyc", ".pyo"}
EXCLUDE_PATHS = {
    "05-evidence/archive-verification.json",  # 归档构建后生成
    "06-logs/build-archive.out",              # 归档构建过程自身的重定向输出
}


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


EVID_DESC = {
    "input-manifest.json": "WP00 冻结输入清单（前置交付身份核验与只读副本）",
    "formal-root-before.json": "正式目录 E:\\Jarvis 全量文件指纹基线（1,511 文件）",
    "formal-root-after.json": "正式目录 E:\\Jarvis 收口全量文件指纹",
    "prior-git-state.json": "整改前 Git 状态（前置交付/冻结副本）",
    "remediation-git-state-final.json": "整改仓库 Git 终态（HEAD/分支/diff/untracked）",
    "gate-smoke-identity.json": "门禁冒烟身份头",
    "wp01-test-results.json": "WP01 验证套件结果（58/58）",
    "wp01-path-matrix.json": "WP01 路径矩阵 20 例（含 junction/symlink 拒绝）",
    "wp01-launch-invalid-roots.json": "WP01 launch.pyw 非法测试根 8 例",
    "wp01-gate-preflight-reject.json": "WP01 门禁非法/缺失测试根拒绝",
    "wp01-other-entries-reject.json": "WP01 其他入口非法测试根拒绝",
    "wp01-entry-inventory.json": "WP01 全启动入口清单与预检/首次写入行号",
    "desktop-shortcut-entry.json": "桌面快捷方式实际入口解析与部署状态",
    "wp02-hardlink-inventory-before.json": "WP02 硬链接盘点（正式/旧测试根各 21）",
    "wp02-hardlink-cleanup.json": "WP02 旧测试根硬链接清除记录",
    "wp02-recycle-hardlink-cleanup.json": "WP02 回收站硬链接精确清理记录",
    "wp02-test-root-copy.json": "WP02 独立复制测试根 21 文件 SHA 与耗时",
    "wp02-test-root-verify.json": "WP02 新测试根复核（无硬链接/无重解析点/SHA 一致）",
    "wp02-acl-applied.json": "WP02 正式共享对象 22 目标 ACL Deny 施加记录",
    "wp02-formal-access-probe.json": "WP02 正式对象只读访问探测（写/删被拒 winerror=5）",
    "wp02-write-block-tests.json": "WP02 写入阻断测试 20/20（专用对象 + 正式探测）",
    "wp02-route-evaluation.json": "WP02 路线 A/B/C 评估与残余风险",
    "wp02-formal-light-after.json": "WP02 正式目录轻量复核",
    "wp03-negative-tests.json": "WP03 负面测试与故障注入 31/31 及正式目录前后保护",
    "wp04-gate-identity.json": "WP04 完整门禁工程身份头（AUTH-02）",
    "wp04-auth01-regression.json": "WP04 AUTH-01 保持性 9/9 + 限定综合回归 6/6",
    "rollback-drill.json": "回滚演练（代码/版本不匹配/ACL 回滚→重施加）",
    "rollback-acl-restored.json": "ACL 回滚后 22 目标 SDDL 恢复记录",
    "rollback-acl-reapplied.json": "ACL 重施加后 22 目标 SDDL 记录",
    "independent-reproduction.json": "独立目录独立进程复现（同机等级）",
    "wp05-formal-protection-final.json": "收口：正式目录全量比对/审计/ACL 终验",
    "archive-verification.json": "归档 ZIP 独立解压逐件复验（归档后产物）",
    "wp02_acl.py": "Win32 安全描述符 DACL 读写工具（WP02 使用）",
    "wp02_setup.py": "WP02 主流程：硬链接盘点/独立复制/ACL 施加/访问探测",
    "wp02_cleanup_recycle_links.py": "WP02 回收站硬链接精确清理脚本",
    "INDEX.json": "证据索引（本文件）",
}
LOG_DESC = {
    "wp01-test.out": "WP01 验证套件原始输出（58/58）",
    "wp01-launch-valid.log": "WP01 launch.pyw 合法测试根启动日志",
    "wp01-gate-nomodel.log": "WP01 门禁空测试根（无模型）失败清理日志",
    "gate-smoke.log": "门禁冒烟日志",
    "wp02-write-block.out": "WP02 写入阻断测试摘要输出",
    "wp02-write-block-run.out": "WP02 写入阻断测试完整输出",
    "wp03-negative.out": "WP03 负面测试与故障注入输出",
    "wp03-run.out": "WP03 运行完整输出",
    "wp04-gate-full.log": "WP04 完整门禁原始输出（14/14）",
    "wp04-auth01-regression.out": "WP04 AUTH-01 保持性与综合回归输出",
    "wp04-auth01-run.out": "WP04 运行完整输出",
    "rollback-code-drill.log": "代码回滚演练日志（含回滚后 SHA 复核）",
    "rollback-code-mismatch-drill.log": "版本不匹配负向回滚演练日志",
    "rollback-acl-restore.log": "ACL 回滚日志",
    "repro-run.out": "独立复现运行输出",
    "formal-final-verify.out": "正式目录全量终验输出",
}


def build_index() -> None:
    entries = []
    for folder, desc_map, kind in [(EVID, EVID_DESC, "evidence"), (LOGS, LOG_DESC, "log")]:
        for p in sorted(folder.iterdir()):
            if not p.is_file() or p.name == "INDEX.json":
                continue
            rel = p.relative_to(WS).as_posix()
            entries.append({
                "path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p),
                "kind": kind, "description": desc_map.get(p.name, f"{kind}: {p.name}"),
            })
    tests = []
    for p in sorted((WS / "02-tests").glob("*.py")):
        tests.append({"path": p.relative_to(WS).as_posix(), "bytes": p.stat().st_size,
                      "sha256": sha256_file(p), "kind": "test-script"})
    index = {
        "schema": "dlos.corr01.evidence-index.v1",
        "generated_utc": utcnow(),
        "entries": entries,
        "test_scripts": tests,
        "counts": {"evidence": sum(1 for e in entries if e["kind"] == "evidence"),
                   "logs": sum(1 for e in entries if e["kind"] == "log"),
                   "test_scripts": len(tests)},
    }
    (EVID / "INDEX.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8", newline="\n")
    rows = "\n".join(
        f"| `{e['path']}` | {e['kind']} | {e['bytes']} | `{e['sha256']}` | {e['description']} |"
        for e in entries)
    trows = "\n".join(f"| `{t['path']}` | {t['bytes']} | `{t['sha256']}` |" for t in tests)
    md = f"""# 17 · 证据索引

机器可读索引：`05-evidence/INDEX.json`（schema `dlos.corr01.evidence-index.v1`，生成于 {index['generated_utc']}）。
统计：证据 {index['counts']['evidence']} 项、日志 {index['counts']['logs']} 项、测试脚本 {index['counts']['test_scripts']} 个。

## 1. 证据与日志

| 路径 | 类型 | 字节 | SHA-256 | 说明 |
|---|---|---|---|---|
{rows}

## 2. 测试脚本

| 路径 | 字节 | SHA-256 |
|---|---|---|
{trows}

## 3. 报告

`03-reports/01-README.md` 至 `21-acceptance-matrix-and-verdict.md` 共 21 份；哈希见 `07-archive/MANIFEST.json` 与 `07-archive/SHA256SUMS.txt`。
"""
    (REP / "17-evidence-index.md").write_text(md, encoding="utf-8", newline="\n")


def scan_package() -> list[dict]:
    files = []
    for dirpath, dirnames, filenames in os.walk(WS):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS and not (Path(dirpath) == WS and d == "07-archive"))
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            rel = p.relative_to(WS).as_posix()
            if p.suffix.lower() in EXCLUDE_SUFFIX or rel in EXCLUDE_PATHS:
                continue
            files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    files.sort(key=lambda x: x["path"])
    return files


def main() -> int:
    t0 = time.time()
    ARCH.mkdir(parents=True, exist_ok=True)
    build_index()
    files = scan_package()
    manifest = {
        "schema": "dlos.corr01.manifest.v1",
        "package": PACKAGE,
        "generated_utc": utcnow(),
        "root": str(WS),
        "counts": {"files": len(files), "total_bytes": sum(f["bytes"] for f in files)},
        "exclusions": {
            "dirs": [".git", "__pycache__", ".pytest_cache", "07-archive"],
            "suffixes": [".pyc", ".pyo"],
            "paths": sorted(EXCLUDE_PATHS),
            "note": "07-archive 为归档容器目录（MANIFEST/SHA256SUMS/ZIP/sidecar 自身）；"
                    "archive-verification.json 为归档构建后的解压复验输出；"
                    ".git 为元数据、__pycache__/pyc 为字节码缓存，均非交付内容。",
        },
        "files": files,
    }
    manifest_path = ARCH / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    # SHA256SUMS：MANIFEST + 全部成员（不含自身）
    sums_lines = [f"{sha256_file(manifest_path)}  07-archive/MANIFEST.json"]
    sums_lines += [f"{f['sha256']}  {f['path']}" for f in files]
    sums_path = ARCH / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8", newline="\n")

    # 构建 ZIP（含 MANIFEST 与 SHA256SUMS）
    members = [("07-archive/MANIFEST.json", manifest_path), ("07-archive/SHA256SUMS.txt", sums_path)]
    members += [(f["path"], WS / f["path"]) for f in files]
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for rel, p in members:
            zf.write(p, arcname=rel)
    zip_sha = sha256_file(ZIP_PATH)
    zip_bytes = ZIP_PATH.stat().st_size
    sidecar = {
        "schema": "dlos.corr01.archive-sidecar.v1",
        "package": PACKAGE,
        "generated_utc": utcnow(),
        "zip": {"path": ZIP_PATH.name, "sha256": zip_sha, "bytes": zip_bytes,
                "member_count": len(members)},
        "manifest": {"path": "07-archive/MANIFEST.json", "sha256": sha256_file(manifest_path),
                     "bytes": manifest_path.stat().st_size, "files": len(files)},
        "sha256sums": {"path": "07-archive/SHA256SUMS.txt", "sha256": sha256_file(sums_path),
                       "bytes": sums_path.stat().st_size, "lines": len(sums_lines)},
    }
    SIDECAR.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # 独立解压复验
    if VERIFY_DIR.exists():
        sys.path.insert(0, str(WS / "01-remediation"))
        from jarvis.isolation import remove_isolated_tree
        remove_isolated_tree(VERIFY_DIR, test_root="E:\\", required_prefix="DLOS-CORR01-ZIPVERIFY")
    VERIFY_DIR.mkdir(parents=True)
    with zipfile.ZipFile(ZIP_PATH) as zf:
        names = zf.namelist()
        zf.extractall(VERIFY_DIR)
    extracted = []
    for dirpath, _dn, fns in os.walk(VERIFY_DIR):
        for fn in fns:
            q = Path(dirpath) / fn
            extracted.append(q.relative_to(VERIFY_DIR).as_posix())
    extracted.sort()
    mismatch_zip = []
    for rel, p in members:
        q = VERIFY_DIR / rel
        if not q.is_file() or sha256_file(q) != sha256_file(p):
            mismatch_zip.append(rel)
    # 逐行核对 SHA256SUMS
    sums_bad = []
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, rel = line.split("  ", 1)
        q = VERIFY_DIR / rel
        if not q.is_file() or sha256_file(q) != h:
            sums_bad.append(rel)
    # 核对 MANIFEST
    m2 = json.loads((VERIFY_DIR / "07-archive" / "MANIFEST.json").read_text(encoding="utf-8"))
    man_bad = []
    for f in m2["files"]:
        q = VERIFY_DIR / f["path"]
        if not q.is_file() or q.stat().st_size != f["bytes"] or sha256_file(q) != f["sha256"]:
            man_bad.append(f["path"])
    set_members = set(r for r, _ in members)
    set_extracted = set(extracted)
    ver = {
        "schema": "dlos.corr01.archive-verification.v1",
        "captured_utc": utcnow(),
        "zip_sha256": zip_sha, "zip_bytes": zip_bytes,
        "member_count_expected": len(members), "member_count_zip": len(names),
        "extracted_count": len(extracted),
        "zip_extract_mismatches": mismatch_zip,
        "sha256sums_lines": len(sums_lines), "sha256sums_mismatches": sums_bad,
        "manifest_files": len(m2["files"]), "manifest_mismatches": man_bad,
        "members_not_extracted": sorted(set_members - set_extracted),
        "extracted_not_in_members": sorted(set_extracted - set_members),
        "checks": {
            "zip_members_equal_extracted": set(names) == set_extracted,
            "all_extracted_hashes_match_source": not mismatch_zip,
            "sha256sums_all_match": not sums_bad,
            "manifest_all_match": not man_bad,
            "manifest_equals_zip_members_minus_archive": set_members == set(names),
        },
        "all_ok": (not mismatch_zip and not sums_bad and not man_bad
                   and set(names) == set_extracted and set_members == set(names)),
        "elapsed_s": round(time.time() - t0, 2),
    }
    (EVID / "archive-verification.json").write_text(
        json.dumps(ver, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"manifest files={len(files)} bytes={manifest['counts']['total_bytes']} zip={zip_bytes} "
          f"({zip_sha[:16]}...) members={len(members)}")
    print(f"verify: all_ok={ver['all_ok']} extracted={len(extracted)} "
          f"mismatches(zip/sums/man)={len(mismatch_zip)}/{len(sums_bad)}/{len(man_bad)} elapsed={ver['elapsed_s']}s")
    # 清理解压目录
    sys.path.insert(0, str(WS / "01-remediation"))
    from jarvis.isolation import remove_isolated_tree
    remove_isolated_tree(VERIFY_DIR, test_root="E:\\", required_prefix="DLOS-CORR01-ZIPVERIFY")
    print("verify dir cleaned:", not VERIFY_DIR.exists())
    return 0 if ver["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
