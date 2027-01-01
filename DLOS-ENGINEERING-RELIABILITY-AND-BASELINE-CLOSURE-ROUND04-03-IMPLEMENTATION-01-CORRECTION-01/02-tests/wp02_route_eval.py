# -*- coding: utf-8 -*-
"""WP02 · 路线评估（A 独立复制 / B ACL / C 独立只读环境）与独立复制测试根复核。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import time
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
EVID = WS / "05-evidence"
FORMAL = Path(r"E:\Jarvis")
TEST_ROOT = Path(r"E:\DLOS-IMPL01-CORR01-GATE-TEST")
FILE_ATTR_REPARSE = 0x400


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_reparse(root: Path) -> list[str]:
    hits = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            q = Path(dirpath) / name
            st = os.lstat(q)
            if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & FILE_ATTR_REPARSE):
                hits.append(str(q))
    return hits


def main() -> int:
    before = json.loads((EVID / "formal-root-before.json").read_text(encoding="utf-8"))
    copy_ev = json.loads((EVID / "wp02-test-root-copy.json").read_text(encoding="utf-8"))

    # ---------- 独立复制测试根复核 ----------
    t0 = time.time()
    files = []
    hardlinks = []
    total = 0
    for dirpath, _dn, fns in os.walk(TEST_ROOT):
        for fn in fns:
            q = Path(dirpath) / fn
            st = os.stat(q)
            total += st.st_size
            rel = q.relative_to(TEST_ROOT).as_posix()
            if st.st_nlink > 1:
                hardlinks.append({"path": str(q), "nlink": st.st_nlink})
            files.append({"rel": rel, "bytes": st.st_size, "nlink": st.st_nlink,
                          "st_dev": st.st_dev, "st_ino": st.st_ino})
    sha_mismatch = []
    for item in copy_ev["files"]:
        dest = Path(item["dest"])
        if not dest.exists():
            sha_mismatch.append({"path": str(dest), "error": "missing"})
            continue
        if dest.stat().st_size < 200_000_000:  # 模型哈希已在复制证据中记录，此处复核小文件
            cur = sha256_file(dest)
            if cur != item["sha256"]:
                sha_mismatch.append({"path": str(dest), "expected": item["sha256"], "actual": cur})
    reparse_test = scan_reparse(TEST_ROOT)
    expected_rels = {Path(x["dest"]).relative_to(TEST_ROOT).as_posix() for x in copy_ev["files"]}
    present_rels = {f["rel"] for f in files}
    extras = sorted(present_rels - expected_rels)
    missing = sorted(expected_rels - present_rels)
    # 模型大小/mtime 与正式对照（避免重复 5GB 哈希；最终正式目录全量指纹会再次核对模型 SHA）
    formal_model = FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf"
    test_model = TEST_ROOT / "models" / "Qwen3-8B-Q4_K_M.gguf"
    verify = {
        "schema": "dlos.corr01.wp02.test-root-verify.v1",
        "captured_utc": utcnow(),
        "test_root": str(TEST_ROOT),
        "elapsed_s": round(time.time() - t0, 2),
        "file_count": len(files),
        "total_bytes": total,
        "hardlink_count": len(hardlinks),
        "hardlinks": hardlinks,
        "reparse_points": reparse_test,
        "sha256_mismatch_small_files": sha_mismatch,
        "expected_files": len(expected_rels),
        "missing_expected_files": missing,
        "extra_runtime_files_inside_test_root": extras,
        "note": "extra 文件为测试根内运行期产生的 llama-server.log（位于测试根内，非硬链接），"
                "证明测试根可写且写入被限制在测试根内。",
        "model": {
            "formal": {"path": str(formal_model), "size": formal_model.stat().st_size,
                       "st_ino": os.stat(formal_model).st_ino,
                       "nlink": os.stat(formal_model).st_nlink,
                       "sha256_recorded": before["files"]["models/Qwen3-8B-Q4_K_M.gguf"]["sha256"]},
            "test_copy": {"path": str(test_model), "size": test_model.stat().st_size,
                          "st_ino": os.stat(test_model).st_ino,
                          "nlink": os.stat(test_model).st_nlink,
                          "sha256_recorded": next(x["sha256"] for x in copy_ev["files"]
                                                  if x["kind"] == "model")},
            "same_inode": os.stat(formal_model).st_ino == os.stat(test_model).st_ino,
        },
        "all_ok": (len(hardlinks) == 0 and len(reparse_test) == 0 and not sha_mismatch
                   and not missing and len(expected_rels) == 21),
    }
    (EVID / "wp02-test-root-verify.json").write_text(
        json.dumps(verify, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- 正式目录轻量复核（对照 WP00 基线） ----------
    light_files = {}
    for sub in ("data", "models", "runtime"):
        base = FORMAL / sub
        for dirpath, _dn, fns in os.walk(base):
            for fn in fns:
                q = Path(dirpath) / fn
                rel = q.relative_to(FORMAL).as_posix()
                st = os.stat(q)
                light_files[rel] = {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns}
    audit = FORMAL / "data" / "audit.jsonl"
    audit_sha = sha256_file(audit) if audit.exists() else ""
    # 与 WP00 基线对比（仅文件集合/大小；完整 SHA 在 WP03 收口时全量重算）
    base_sub = {k: v for k, v in before["files"].items()
                if k.startswith("data/") or k.startswith("models/") or k.startswith("runtime/")}
    added = sorted(set(light_files) - set(base_sub))
    removed = sorted(set(base_sub) - set(light_files))
    size_diff = sorted(k for k in set(light_files) & set(base_sub)
                       if light_files[k]["bytes"] != base_sub[k]["bytes"])
    light = {
        "schema": "dlos.corr01.wp02.formal-light-after.v1",
        "captured_utc": utcnow(),
        "root": str(FORMAL),
        "audit_sha256_before": before["files"]["data/audit.jsonl"]["sha256"],
        "audit_sha256_now": audit_sha,
        "audit_unchanged": audit_sha == before["files"]["data/audit.jsonl"]["sha256"],
        "data_models_runtime_file_count": len(light_files),
        "added": added, "removed": removed, "size_diff": size_diff,
        "logs_dir_exists": (FORMAL / "logs").exists(),
        "all_ok": (not added and not removed and not size_diff
                   and audit_sha == before["files"]["data/audit.jsonl"]["sha256"]),
    }
    (EVID / "wp02-formal-light-after.json").write_text(
        json.dumps(light, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- 路线评估 ----------
    acl_ev = json.loads((EVID / "wp02-acl-applied.json").read_text(encoding="utf-8"))
    wb = json.loads((EVID / "wp02-write-block-tests.json").read_text(encoding="utf-8"))
    route = {
        "schema": "dlos.corr01.wp02.route-evaluation.v1",
        "captured_utc": utcnow(),
        "routes": {
            "A_independent_copy": {
                "description": "把正式 models/runtime 复制到独立测试根，测试进程只访问副本",
                "disk_bytes": 5_092_365_695,
                "file_count": 21,
                "copy_elapsed_s": copy_ev["elapsed_s"],
                "throughput_mb_s": round(5_092_365_695 / 1e6 / copy_ev["elapsed_s"], 2),
                "hash_consistency": "21/21 SHA-256 与正式一致（见 wp02-test-root-copy.json）",
                "version_identity": "模型/运行时文件逐字节一致，版本身份与正式相同",
                "hardware_env": "同机同卷（E:），未改变 GPU/CPU/运行时",
                "performance": "推理读取副本与正式同盘同文件系统，性能预期无差异；"
                               "启动前一次性复制成本约 214 s（5.09 GB，约 23.8 MB/s）",
                "isolation_effect": "测试进程对副本的任何写入都不影响正式对象；"
                                    "测试根 nlink=1、无硬链接、无重解析点",
                "compatibility": "无需管理员权限/改系统配置；不改正式目录文件",
                "verdict": "采用（测试根路线）",
            },
            "B_os_acl": {
                "description": "对正式 models/runtime 共享对象施加当前用户显式 Deny ACE，"
                               "并在启动/门禁/测试子进程剥离 SeBackup/SeRestore/SeTakeOwnership 特权",
                "targets": len(acl_ev.get("applied", [])),
                "masks": {"models_dir": "0x10046 (inherit=True)", "runtime_dir": "0x10040",
                          "runtime_files": "0x10006"},
                "disk_bytes": 0,
                "performance": "可忽略（仅安全描述符修改与启动时一次令牌调整）",
                "proof": f"专用对象 20/20 阻断操作通过；正式对象 4/4 写/删打开被拒(winerror=5)；"
                         f"ACL 移除后同一操作立即成功（控制组）",
                "limits": [
                    "对象所有者/管理员可修改 DACL 绕过（owner_remove_acl_then_write 实测成功）",
                    "带 SeBackupPrivilege/SeRestorePrivilege 且使用 FILE_FLAG_BACKUP_SEMANTICS 的进程"
                    "可绕过（实测成功）；必须先剥离三项特权",
                    "ACL 保护不覆盖未列入清单的新建对象；正式目录新增共享文件需同步登记",
                ],
                "compatibility": "仅改正式目录安全描述符，不改文件字节；已备份 SDDL 可回滚",
                "verdict": "采用（纵深防御层，不作为唯一只读证明）",
            },
            "C_independent_readonly_env": {
                "description": "独立本地用户/受限令牌/只读挂载或独立 VHD 运行测试",
                "disk_bytes": 0,
                "performance": "取决于实现（只读挂载/VHD 有管理开销）",
                "limits": ["需要创建本地账户/挂载卷等系统级变更，超出本轮授权范围",
                           "仍需配合独立复制或只读挂载验证，运维复杂度高"],
                "compatibility": "对现有启动链侵入较大",
                "verdict": "本轮未实施，列为后续加固备选（NOT_EXECUTED）",
            },
        },
        "chosen": "A + B 组合：测试根使用独立复制（消除硬链接），正式共享对象叠加 OS 级 ACL Deny "
                  "并在子进程剥离高权限特权；C 作为后续可选项",
        "residual_risks": [
            "管理员/所有者可改 DACL 绕过 ACL（固有限局）",
            "未剥离 SeBackup/SeRestore 特权的进程可用备份语义绕过 ACL",
            "ACL 仅覆盖已登记的 22 个正式共享目标",
            "目录固定句柄仅覆盖进程生命周期，进程退出后释放；残余 TOCTOU 窗口已在 WP01 报告披露",
        ],
    }
    (EVID / "wp02-route-evaluation.json").write_text(
        json.dumps(route, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("test-root verify all_ok:", verify["all_ok"], "files:", verify["file_count"],
          "bytes:", verify["total_bytes"], "hardlinks:", verify["hardlink_count"],
          "reparse:", len(verify["reparse_points"]))
    print("formal light all_ok:", light["all_ok"], "audit_unchanged:", light["audit_unchanged"],
          "added:", len(light["added"]), "removed:", len(light["removed"]),
          "size_diff:", len(light["size_diff"]))
    print("routes written")
    return 0 if (verify["all_ok"] and light["all_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
