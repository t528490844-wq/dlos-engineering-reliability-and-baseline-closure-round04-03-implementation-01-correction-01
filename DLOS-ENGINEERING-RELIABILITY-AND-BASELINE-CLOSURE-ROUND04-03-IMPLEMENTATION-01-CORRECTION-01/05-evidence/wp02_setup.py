# -*- coding: utf-8 -*-
"""WP02：硬链接/共享对象盘点、消除旧测试根硬链接、独立复制新测试根、正式共享文件 ACL 写保护。

只读正式目录内容（复制/哈希/ACL），不修改任何正式文件字节。
副作用：
- 删除 E:\\DLOS-IMPL01-GATE-TEST 中 21 个指向正式文件的硬链接（仅链接本身，不删除正式文件）；
- 在 E:\\DLOS-IMPL01-CORR01-GATE-TEST 创建独立副本（模型 5GB + runtime 文件）；
- 对 E:\\Jarvis\\models 与 runtime 共享文件施加显式 Deny ACE（备份 SDDL 于 04-rollback/acl-backup/）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "01-remediation"))
sys.path.insert(0, str(BASE / "05-evidence"))
import wp02_acl as acl  # noqa: E402
from jarvis.isolation import (disable_elevated_file_privileges, pure_preflight,  # noqa: E402
                              initialize_test_paths)
from jarvis.config import Paths  # noqa: E402

FORMAL = Path(r"E:\Jarvis")
OLD_ROOT = Path(r"E:\DLOS-IMPL01-GATE-TEST")
NEW_ROOT = Path(r"E:\DLOS-IMPL01-CORR01-GATE-TEST")
EVID = BASE / "05-evidence"
BACKUP_DIR = BASE / "04-rollback" / "acl-backup"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def inventory(root: Path) -> list[dict]:
    items = []
    if not root.exists():
        return items
    for dp, dn, fn in os.walk(root):
        for name in fn:
            p = Path(dp) / name
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
                items.append({
                    "path": str(p), "link_type": "hardlink",
                    "nlink": int(st.st_nlink), "bytes": int(st.st_size),
                    "st_dev": int(st.st_dev), "st_ino": int(st.st_ino),
                })
    return items


def main() -> int:
    ts = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    EVID.mkdir(exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    sid = acl.current_user_sid()

    # ---------- 1. 盘点（链接 + 重解析点） ----------
    inv = {
        "schema": "dlos.corr01.wp02.hardlink-inventory.v1",
        "captured_utc": ts(),
        "current_user_sid": sid,
        "formal_root": str(FORMAL),
        "old_test_root": str(OLD_ROOT),
        "formal_hardlinks": inventory(FORMAL),
        "old_test_root_hardlinks": inventory(OLD_ROOT),
        "note": "仅统计 nlink>1 的常规文件；重解析点另由 isolation.find_reparse_components 扫描。",
    }
    (EVID / "wp02-hardlink-inventory-before.json").write_text(
        json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("before: formal hardlinks", len(inv["formal_hardlinks"]),
          "old test root hardlinks", len(inv["old_test_root_hardlinks"]))

    # ---------- 2. 消除旧测试根中的硬链接（只 unlink 旧测试根里的链接） ----------
    removed = []
    for item in inv["old_test_root_hardlinks"]:
        p = Path(item["path"])
        # 安全检查：必须位于旧测试根内，且正式目录中确实存在同名同 inode 对象
        if not str(p.resolve()).lower().startswith(str(OLD_ROOT.resolve()).lower() + os.sep):
            raise RuntimeError(f"refuse to unlink outside old test root: {p}")
        rel = p.relative_to(OLD_ROOT)
        formal_cand = FORMAL / rel
        if not formal_cand.exists():
            raise RuntimeError(f"formal counterpart missing, refuse: {p} -> {formal_cand}")
        fs = os.stat(formal_cand)
        if fs.st_ino != item["st_ino"] or fs.st_dev != item["st_dev"]:
            raise RuntimeError(f"inode mismatch, refuse: {p} vs {formal_cand}")
        p.unlink()
        after = os.stat(formal_cand)
        removed.append({
            "unlinked_test_root_link": str(p), "formal_object": str(formal_cand),
            "formal_nlink_before": item["nlink"], "formal_nlink_after": int(after.st_nlink),
            "formal_still_exists": formal_cand.exists(), "formal_bytes": int(after.st_size),
        })
    print("removed old hardlinks:", len(removed))
    inv_after = {
        "schema": "dlos.corr01.wp02.hardlink-cleanup.v1",
        "captured_utc": ts(),
        "removed_count": len(removed),
        "removed": removed,
        "formal_hardlinks_after": inventory(FORMAL),
        "old_test_root_hardlinks_after": inventory(OLD_ROOT),
    }
    (EVID / "wp02-hardlink-cleanup.json").write_text(
        json.dumps(inv_after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("after cleanup: formal hardlinks", len(inv_after["formal_hardlinks_after"]),
          "old test root", len(inv_after["old_test_root_hardlinks_after"]))

    # ---------- 3. 建立独立复制的新测试根 ----------
    # 纯预检：新测试根路径合法且不触碰正式目录
    rep = pure_preflight(test_root=str(NEW_ROOT), planned_paths=Paths.resolve(NEW_ROOT).writable_paths())
    assert rep["boundary_check"] == "PASS", rep
    if NEW_ROOT.exists():
        # 仅允许清理本轮自己的测试根（精确名称检查）
        if NEW_ROOT.name != "DLOS-IMPL01-CORR01-GATE-TEST":
            raise RuntimeError("unexpected NEW_ROOT")
        shutil.rmtree(NEW_ROOT)
    paths = Paths.resolve(NEW_ROOT)
    initialize_test_paths(paths)   # 创建目录并固定（本进程退出后释放句柄）
    (NEW_ROOT / "deps").mkdir(exist_ok=True)

    copy_records = []
    t0 = time.time()
    # 模型：独立复制（禁止硬链接）
    src_model = FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf"
    dst_model = NEW_ROOT / "models" / src_model.name
    print("copying model 5GB (independent copy)...")
    shutil.copyfile(src_model, dst_model)
    src_sha = sha256(src_model)
    dst_sha = sha256(dst_model)
    assert src_sha == dst_sha, "model copy hash mismatch"
    assert os.stat(dst_model).st_nlink == 1
    assert os.stat(src_model).st_ino != os.stat(dst_model).st_ino
    copy_records.append({
        "kind": "model", "source": str(src_model), "dest": str(dst_model),
        "bytes": dst_model.stat().st_size, "sha256": dst_sha,
        "source_sha256": src_sha, "dest_nlink": int(os.stat(dst_model).st_nlink),
        "same_inode": os.stat(src_model).st_ino == os.stat(dst_model).st_ino,
    })
    # runtime：独立复制所有常规文件（不含正式 llama-server.log，测试自己写日志）
    for src in sorted((FORMAL / "runtime").iterdir()):
        if not src.is_file() or src.name == "llama-server.log":
            continue
        dst = NEW_ROOT / "runtime" / src.name
        shutil.copy2(src, dst)
        s_sha, d_sha = sha256(src), sha256(dst)
        assert s_sha == d_sha, f"runtime copy mismatch {src.name}"
        assert os.stat(dst).st_nlink == 1
        copy_records.append({
            "kind": "runtime", "source": str(src), "dest": str(dst),
            "bytes": dst.stat().st_size, "sha256": d_sha, "source_sha256": s_sha,
            "dest_nlink": int(os.stat(dst).st_nlink),
            "same_inode": os.stat(src).st_ino == os.stat(dst).st_ino,
        })
    # 新测试根内不得存在任何硬链接或重解析点
    new_links = inventory(NEW_ROOT)
    assert new_links == [], new_links
    copy_info = {
        "schema": "dlos.corr01.wp02.test-root-independent-copy.v1",
        "captured_utc": ts(),
        "test_root": str(NEW_ROOT),
        "elapsed_s": round(time.time() - t0, 2),
        "copy_method": "shutil.copyfile/copy2 (independent copy, no hardlinks/symlinks)",
        "files": copy_records,
        "hardlinks_in_new_root": new_links,
        "total_bytes": sum(r["bytes"] for r in copy_records),
    }
    (EVID / "wp02-test-root-copy.json").write_text(
        json.dumps(copy_info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("test root copy done:", len(copy_records), "files", copy_info["total_bytes"], "bytes",
          "in", copy_info["elapsed_s"], "s")

    # ---------- 4. 备份正式 ACL，并施加写保护 ----------
    backup = {
        "schema": "dlos.corr01.wp02.acl-backup.v1",
        "captured_utc": ts(),
        "sid": sid,
        "targets": {},
    }
    targets: list[Path] = [FORMAL / "models", FORMAL / "runtime"]
    targets += sorted(p for p in (FORMAL / "models").rglob("*") if p.is_file())
    targets += sorted(p for p in (FORMAL / "runtime").iterdir() if p.is_file())
    for p in targets:
        backup["targets"][str(p)] = {
            "is_dir": p.is_dir(),
            "sddl": acl.get_dacl_sddl(p),
        }
    (BACKUP_DIR / "formal-acl-before.json").write_text(
        json.dumps(backup, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    applied = []
    # models 目录：继承式拒绝 写数据/追加/删除/删除子项/新建文件与子目录 (0x10046)
    before = acl.get_dacl_sddl(FORMAL / "models")
    after = acl.add_deny_ace(FORMAL / "models", sid, 0x10046, inherit=True)
    applied.append({"path": str(FORMAL / "models"), "mask": "0x10046", "inherit": True,
                    "before": before, "after": after})
    # runtime 目录：拒绝 删除目录/删除子项 (0x10040)
    before = acl.get_dacl_sddl(FORMAL / "runtime")
    after = acl.add_deny_ace(FORMAL / "runtime", sid, 0x10040, inherit=False)
    applied.append({"path": str(FORMAL / "runtime"), "mask": "0x10040", "inherit": False,
                    "before": before, "after": after})
    # runtime 共享文件（除 llama-server.log）：拒绝 写数据/追加/删除 (0x10006)
    for src in sorted((FORMAL / "runtime").iterdir()):
        if not src.is_file() or src.name == "llama-server.log":
            continue
        before = acl.get_dacl_sddl(src)
        after = acl.add_deny_ace(src, sid, 0x10006, inherit=False)
        applied.append({"path": str(src), "mask": "0x10006", "inherit": False,
                        "before": before, "after": after})
    acl_info = {
        "schema": "dlos.corr01.wp02.acl-applied.v1",
        "captured_utc": ts(),
        "sid": sid,
        "backup_file": str(BACKUP_DIR / "formal-acl-before.json"),
        "applied": applied,
    }
    (EVID / "wp02-acl-applied.json").write_text(
        json.dumps(acl_info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("ACL applied to", len(applied), "targets")

    # ---------- 5. 有效访问探测（只读探测，不做破坏性写入；先移除备份/还原特权） ----------
    drop = disable_elevated_file_privileges()
    probes = []
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CreateFileW.restype = ctypes.c_void_p
    INVALID = ctypes.c_void_p(-1).value

    def access_probe(path: Path, access: int) -> dict:
        h = k32.CreateFileW(str(path), access, 7, None, 3, 0, None)
        err = ctypes.get_last_error()
        ok = not (h is None or h == INVALID)
        if ok:
            k32.CloseHandle(ctypes.c_void_p(h))
        return {"path": str(path), "access": hex(access), "granted": ok, "winerror": err}

    for p in [FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf",
              FORMAL / "runtime" / "llama-server.exe",
              FORMAL / "runtime" / "ggml-vulkan.dll"]:
        probes.append({"read": access_probe(p, 0x80000000), "write": access_probe(p, 0x40000000),
                       "delete": access_probe(p, 0x10000)})
    # 目录写/删探测
    for d in [FORMAL / "models", FORMAL / "runtime"]:
        probes.append({"dir": str(d), "add_file": access_probe(d, 0x0002),
                       "delete": access_probe(d, 0x10000)})
    probe_info = {
        "schema": "dlos.corr01.wp02.formal-access-probe.v1",
        "captured_utc": ts(),
        "privilege_drop": drop,
        "note": "只打开句柄做访问检查，不写入/不删除任何字节；GENERIC_WRITE 被拒绝(winerror=5)证明权限层阻断。",
        "probes": probes,
    }
    (EVID / "wp02-formal-access-probe.json").write_text(
        json.dumps(probe_info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(probes, ensure_ascii=False, indent=1)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
