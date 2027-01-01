# -*- coding: utf-8 -*-
"""WP02 · 硬链接/共享文件写保护实际阻断测试。

安全边界：
  * 所有破坏性写入操作只在专用可销毁对象 E:\\DLOS-CORR01-WP02-DEDICATED 上进行；
  * 对正式 E:\\Jarvis 共享模型/运行时仅做“打开即关”的访问探测（GENERIC_WRITE / DELETE），
    不写入、不截断、不删除任何字节；
  * 每个操作在独立子进程中执行，记录运行身份、特权、返回码/错误码、操作前后 SHA。

用法：
  python -X utf8 02-tests/test_wp02_write_block.py            # 父进程：跑完整套件
  python -X utf8 02-tests/test_wp02_write_block.py --child ... # 内部子进程操作
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
REMED = WS / "01-remediation"
EVID = WS / "05-evidence"
LOGS = WS / "06-logs"
BASE = Path(r"E:\DLOS-CORR01-WP02-DEDICATED")
PROT_D = BASE / "protected.bin"
ALIAS_L = BASE / "alias.bin"
PROT_DIR = BASE / "prot_dir"
INNER = PROT_DIR / "inner.bin"
FORMAL = Path(r"E:\Jarvis")
FORMAL_MODEL = FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf"
FORMAL_RUNTIME = [FORMAL / "runtime" / "llama-server.exe", FORMAL / "runtime" / "llama.dll",
                  FORMAL / "runtime" / "backend-manifest.json"]
SID = "S-1-5-21-110481005-1684135374-2650112510-1001"
FILE_MASK = 0x10006      # DELETE | WRITE_DATA/ADD_FILE | APPEND_DATA
DIR_MASK = 0x10046       # DELETE | DELETE_CHILD | ADD_FILE | ADD_SUBDIRECTORY
PAYLOAD = (b"DLOS-CORR01 dedicated hardlink write-block test object\n" * 20000)

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                             wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.DeleteFileW.argtypes = [wintypes.LPCWSTR]
_k32.DeleteFileW.restype = wintypes.BOOL
_k32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
_k32.WriteFile.restype = wintypes.BOOL


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ 子进程侧
def child_main(argv: list[str]) -> int:
    op, path_s, arg, drop_flag = argv[0], argv[1], (argv[2] if len(argv) > 2 else ""), argv[3]
    sys.path.insert(0, str(REMED))
    res: dict = {"op": op, "path": path_s, "arg": arg, "drop_requested": drop_flag == "1",
                 "pid": os.getpid(), "ok": False, "error_type": "", "errno": None,
                 "winerror": None, "message": "", "drop": None}
    if drop_flag == "1":
        try:
            from jarvis.isolation import disable_elevated_file_privileges
            res["drop"] = disable_elevated_file_privileges()
        except Exception as e:  # pragma: no cover
            res["drop"] = {"error": f"{type(e).__name__}: {e}"}

    p = Path(path_s)
    try:
        if op == "overwrite":
            with open(p, "r+b") as f:
                f.write(b"X")
                f.flush()
            res["ok"] = True
        elif op == "write_new":
            with open(p, "wb") as f:
                f.write(b"OVERWRITE-VIA-NEW-HANDLE")
            res["ok"] = True
        elif op == "append":
            with open(p, "ab") as f:
                f.write(b"APPEND")
                f.flush()
            res["ok"] = True
        elif op == "truncate":
            os.truncate(p, 0)
            res["ok"] = True
        elif op == "rename":
            os.rename(p, arg)
            res["ok"] = True
        elif op == "replace":
            os.replace(arg, p)
            res["ok"] = True
        elif op == "delete_raw":
            ok = bool(_k32.DeleteFileW(str(p)))
            if not ok:
                err = ctypes.get_last_error()
                res["winerror"] = err
                res["message"] = ctypes.FormatError(err).strip()
            res["ok"] = ok
        elif op == "delete_os":
            os.remove(p)
            res["ok"] = True
        elif op == "create_file_in_dir":
            with open(p / "new.txt", "w", encoding="utf-8") as f:
                f.write("new")
            res["ok"] = True
        elif op == "probe_write_open":
            h = _k32.CreateFileW(str(p), 0x40000000, 7, None, 3, 0x80, None)
            if h == wintypes.HANDLE(-1).value or h is None:
                err = ctypes.get_last_error()
                res["winerror"] = err
                res["message"] = ctypes.FormatError(err).strip()
            else:
                _k32.CloseHandle(h)
                res["ok"] = True
        elif op == "probe_delete_open":
            h = _k32.CreateFileW(str(p), 0x10000, 7, None, 3, 0x80, None)
            if h == wintypes.HANDLE(-1).value or h is None:
                err = ctypes.get_last_error()
                res["winerror"] = err
                res["message"] = ctypes.FormatError(err).strip()
            else:
                _k32.CloseHandle(h)
                res["ok"] = True
        elif op == "backup_write_probe":
            # FILE_FLAG_BACKUP_SEMANTICS + GENERIC_WRITE：SeRestorePrivilege 可绕过 ACL 写检查
            h = _k32.CreateFileW(str(p), 0x40000000, 0, None, 3, 0x02000000, None)
            if h == wintypes.HANDLE(-1).value or h is None:
                err = ctypes.get_last_error()
                res["winerror"] = err
                res["message"] = ctypes.FormatError(err).strip()
            else:
                data = b"BACKUP-SEMANTICS-WRITE"
                written = wintypes.DWORD(0)
                ok = bool(_k32.WriteFile(h, data, len(data), ctypes.byref(written), None))
                _k32.CloseHandle(h)
                res["ok"] = ok
                res["written"] = int(written.value)
        elif op == "owner_remove_acl_then_write":
            sys.path.insert(0, str(EVID))
            import wp02_acl as acl
            res["sddl_after_remove"] = acl.remove_deny_ace(p, SID, FILE_MASK, inherit=False)
            with open(p, "r+b") as f:
                f.write(b"OWNER-CHANGED-ACL-THEN-WROTE")
                f.flush()
            res["ok"] = True
        else:
            res["error_type"] = "UnknownOp"
    except Exception as e:
        res["error_type"] = type(e).__name__
        res["errno"] = getattr(e, "errno", None)
        res["winerror"] = getattr(e, "winerror", None)
        res["message"] = str(e)[:300]
    print(json.dumps(res, ensure_ascii=False))
    return 0


# ------------------------------------------------------------------ 父进程侧
def run_child(op: str, path: Path, arg: str = "", drop: bool = True, timeout: int = 30) -> dict:
    r = subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--child",
         op, str(path), arg, "1" if drop else "0"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    line = ""
    for ln in reversed((r.stdout or "").splitlines()):
        if ln.strip().startswith("{"):
            line = ln.strip()
            break
    try:
        d = json.loads(line)
    except Exception:
        d = {"op": op, "path": str(path), "parse_error": True,
             "stdout_tail": (r.stdout or "")[-300:], "stderr_tail": (r.stderr or "")[-300:]}
    d["rc"] = r.returncode
    return d


def whoami(*args: str) -> str:
    r = subprocess.run(["whoami", *args], capture_output=True)
    return r.stdout.decode("gbk", "replace").strip()


_BASE_SDDL = {"v": None}


def cleanup_base() -> None:
    sys.path.insert(0, str(REMED))
    sys.path.insert(0, str(EVID))
    from jarvis.isolation import remove_isolated_tree
    if BASE.exists():
        if _BASE_SDDL["v"]:
            try:
                import wp02_acl as _acl
                _acl.set_dacl_sddl(BASE, _BASE_SDDL["v"])
            except Exception:
                pass
        try:
            remove_isolated_tree(BASE, test_root="E:\\", required_prefix="DLOS-CORR01-WP02-DEDICATED")
        except Exception:
            pass


def stat_of(p: Path) -> dict:
    st = os.stat(p)
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "st_dev": st.st_dev,
            "st_ino": st.st_ino, "nlink": st.st_nlink}


def main() -> int:
    sys.path.insert(0, str(EVID))
    import wp02_acl as acl

    lines: list[str] = []

    def log(s: str) -> None:
        lines.append(s)
        print(s)

    ev: dict = {
        "schema": "dlos.corr01.wp02.write-block-tests.v1",
        "captured_utc": utcnow(),
        "identity": {
            "whoami_user": whoami("/user"),
            "whoami_groups": whoami("/groups"),
            "whoami_priv": whoami("/priv"),
            "note": "当前交互用户属于 BUILTIN\\Administrators 且为 High Mandatory Level；"
                    "Python 子进程默认启用 SeBackupPrivilege/SeRestorePrivilege，可绕过 ACL，"
                    "因此测试子进程先调用 disable_elevated_file_privileges() 移除三项特权。",
        },
        "dedicated_object": {
            "base": str(BASE), "file": str(PROT_D), "alias_hardlink": str(ALIAS_L),
            "prot_dir": str(PROT_DIR), "inner": str(INNER),
            "acl_mask_file": f"0x{FILE_MASK:X}", "acl_mask_dir": f"0x{DIR_MASK:X}",
            "sid": SID,
        },
        "operations": [],
        "control": {},
        "residual_risk_demos": {},
        "formal_probes": [],
        "acl_evidence": {},
    }
    ok_all = True

    def record(name: str, passed: bool, detail: dict) -> None:
        nonlocal ok_all
        ok_all = ok_all and passed
        ev["operations"].append({"name": name, "passed": passed, **detail})
        log(f"  [{'ok' if passed else 'FAIL'}] {name}  {json.dumps(detail, ensure_ascii=False)[:240]}")

    cleanup_base()
    BASE.mkdir(parents=True)
    _BASE_SDDL["v"] = acl.get_dacl_sddl(BASE)
    import atexit
    atexit.register(cleanup_base)
    PROT_D.write_bytes(PAYLOAD)
    os.link(PROT_D, ALIAS_L)
    PROT_DIR.mkdir()
    INNER.write_bytes(b"inner-file-for-directory-protection\n")
    orig_sha = sha256_file(PROT_D)
    ev["dedicated_object"]["original_sha256"] = orig_sha
    ev["dedicated_object"]["bytes"] = len(PAYLOAD)

    # 施加与正式共享对象同类的 ACL Deny（父目录 DELETE_CHILD + 文件 DELETE/WRITE/APPEND）
    base_before = acl.get_dacl_sddl(BASE)
    base_after = acl.add_deny_ace(BASE, SID, DIR_MASK, inherit=False)
    before_sddl = acl.get_dacl_sddl(PROT_D)
    after_sddl = acl.add_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    dir_before = acl.get_dacl_sddl(PROT_DIR)
    dir_after = acl.add_deny_ace(PROT_DIR, SID, DIR_MASK, inherit=False)
    inner_before = acl.get_dacl_sddl(INNER)
    inner_after = acl.add_deny_ace(INNER, SID, FILE_MASK, inherit=False)
    ev["acl_evidence"]["dedicated"] = {
        "base_before": base_before, "base_after": base_after,
        "file_before": before_sddl, "file_after": after_sddl,
        "dir_before": dir_before, "dir_after": dir_after,
        "inner_before": inner_before, "inner_after": inner_after,
        "alias_sddl_same_object": acl.get_dacl_sddl(ALIAS_L),
    }
    log(f"[setup] dedicated object sha={orig_sha[:16]}… nlink={os.stat(PROT_D).st_nlink}")

    # 正式共享对象当前 DACL（继承/显式）
    for fp in [FORMAL_MODEL, *FORMAL_RUNTIME, FORMAL / "models", FORMAL / "runtime"]:
        ev["acl_evidence"].setdefault("formal", {})[str(fp)] = acl.get_dacl_sddl(fp)

    # 破坏性操作（特权已剥离；仅专用对象）
    ops = [
        ("overwrite_dedicated", "overwrite", PROT_D, ""),
        ("overwrite_via_hardlink_alias", "overwrite", ALIAS_L, ""),
        ("write_new_handle_via_alias", "write_new", ALIAS_L, ""),
        ("append_via_alias", "append", ALIAS_L, ""),
        ("truncate_dedicated", "truncate", PROT_D, ""),
        ("rename_dedicated", "rename", PROT_D, str(BASE / "renamed.bin")),
        ("replace_via_other_file", "replace", PROT_D, str(ALIAS_L)),
        ("delete_raw_win32", "delete_raw", PROT_D, ""),
        ("delete_os_remove", "delete_os", PROT_D, ""),
        ("delete_raw_via_alias", "delete_raw", ALIAS_L, ""),
        ("dir_create_new_file", "create_file_in_dir", PROT_DIR, ""),
        ("dir_delete_child_raw", "delete_raw", INNER, ""),
        ("dir_rename_child", "rename", INNER, str(PROT_DIR / "inner-renamed.bin")),
    ]
    for name, op, path, arg in ops:
        before = sha256_file(PROT_D)
        r = run_child(op, path, arg, drop=True)
        after = sha256_file(PROT_D) if PROT_D.exists() else ""
        blocked = (r.get("ok") is False)
        unchanged = (after == before == orig_sha)
        still_linked = PROT_D.exists() and ALIAS_L.exists() and os.stat(PROT_D).st_nlink == 2
        passed = blocked and unchanged and still_linked
        record(name, passed, {
            "child": r, "sha_before": before, "sha_after": after,
            "unchanged": unchanged, "nlink": os.stat(PROT_D).st_nlink if PROT_D.exists() else 0,
            "blocked_by_permission_layer": blocked and unchanged,
        })

    # 控制组：移除 ACL 后同一操作应成功（证明阻断来自 ACL 权限层，而非代码未执行）
    restored_sddl = acl.remove_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    ctrl = run_child("overwrite", PROT_D, "", drop=True)
    ctrl_sha = sha256_file(PROT_D)
    ctrl_ok = (ctrl.get("ok") is True and ctrl_sha != orig_sha)
    record("control_acl_removed_write_succeeds", ctrl_ok, {
        "child": ctrl, "sddl_after_remove": restored_sddl,
        "sha_before": orig_sha, "sha_after": ctrl_sha,
        "conclusion": "同一子进程同一操作在移除 Deny ACE 后立即成功，证明前述阻断由权限层(ACL)生效",
    })
    # 恢复专用对象内容与 ACL 以便后续演示
    acl.remove_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    PROT_D.write_bytes(PAYLOAD)
    acl.add_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    ev["control"] = {"restored_sha256": sha256_file(PROT_D), "orig_sha256": orig_sha}

    # 残余风险演示 1：SeRestorePrivilege + FILE_FLAG_BACKUP_SEMANTICS 可绕过 ACL（仅专用对象）
    bypass = run_child("backup_write_probe", PROT_D, "", drop=False)
    bypass_drop = run_child("backup_write_probe", PROT_D, "", drop=True)
    bypass_sha = sha256_file(PROT_D)
    ev["residual_risk_demos"]["backup_semantics_privilege_bypass"] = {
        "without_drop": bypass, "with_drop": bypass_drop,
        "sha_before": orig_sha, "sha_after": bypass_sha,
        "bypass_possible_with_privileges": bool(bypass.get("ok") is True),
        "blocked_after_drop": bool(bypass_drop.get("ok") is False),
        "note": "带 SeRestorePrivilege/SeBackupPrivilege 且使用 FILE_FLAG_BACKUP_SEMANTICS 的进程"
                "可绕过 ACL 写检查；剥离三项特权后同一调用被权限层拒绝（winerror=5）。"
                "因此正式启动/门禁/测试子进程必须先调用 disable_elevated_file_privileges()。",
    }
    record("residual_demo_backup_semantics_after_drop_blocked",
           bypass_drop.get("ok") is False and bypass_drop.get("winerror") == 5, {
               "without_drop_ok": bypass.get("ok"), "with_drop": bypass_drop,
               "note": "已记录特权绕过路径与剥离后的阻断",
           })
    acl.remove_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    PROT_D.write_bytes(PAYLOAD)
    acl.add_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)

    # 残余风险演示 2：所有者/管理员可改回 DACL 再写入（仅专用对象）
    owner_demo = run_child("owner_remove_acl_then_write", PROT_D, "", drop=True)
    ev["residual_risk_demos"]["owner_admin_can_change_acl"] = {
        "child": owner_demo, "can_change_acl_and_write": bool(owner_demo.get("ok") is True),
        "note": "ACL 不能防御对象所有者/管理员主动修改安全描述符；这是 ACL 方案的固有限局，"
                "必须在报告中披露，不能宣称绝对只读。",
    }
    record("residual_demo_owner_can_change_acl", owner_demo.get("ok") is True, {
        "child": owner_demo, "note": "已记录为 ACL 固有限局",
    })
    acl.remove_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)
    PROT_D.write_bytes(PAYLOAD)
    acl.add_deny_ace(PROT_D, SID, FILE_MASK, inherit=False)

    # 正式共享对象：只读探测（GENERIC_WRITE / DELETE 打开即关，不写任何字节）
    log("[formal] 对正式共享对象做非破坏性访问探测（剥离特权）")
    for fp in [FORMAL_MODEL, *FORMAL_RUNTIME]:
        before_stat = stat_of(fp)
        before_sha = sha256_file(fp) if fp.stat().st_size < 10_000_000 else None
        w = run_child("probe_write_open", fp, "", drop=True)
        d = run_child("probe_delete_open", fp, "", drop=True)
        r = run_child("probe_write_open", fp, "", drop=False)
        after_stat = stat_of(fp)
        after_sha = sha256_file(fp) if fp.stat().st_size < 10_000_000 else None
        blocked = (w.get("ok") is False and d.get("ok") is False
                   and w.get("winerror") == 5 and d.get("winerror") == 5)
        unchanged = (before_stat == after_stat and before_sha == after_sha)
        ev["formal_probes"].append({
            "path": str(fp), "write_open_drop": w, "delete_open_drop": d,
            "write_open_no_drop": r,
            "stat_before": before_stat, "stat_after": after_stat,
            "sha_before": before_sha, "sha_after": after_sha,
            "blocked": blocked, "unchanged": unchanged,
            "sddl": ev["acl_evidence"]["formal"][str(fp)],
        })
        record("formal_probe:" + fp.name, blocked and unchanged, {
            "write_winerror": w.get("winerror"), "delete_winerror": d.get("winerror"),
            "no_drop_write_ok": r.get("ok"), "unchanged": unchanged,
        })

    ev["all_ok"] = ok_all
    ev["summary"] = {
        "operations": len(ev["operations"]),
        "passed": sum(1 for x in ev["operations"] if x["passed"]),
        "formal_probes": len(ev["formal_probes"]),
        "formal_blocked": sum(1 for x in ev["formal_probes"] if x["blocked"] and x["unchanged"]),
    }
    (EVID / "wp02-write-block-tests.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # 清理专用对象（精确、经 Win32 删除）
    cleanup_base()
    log(f"[cleanup] dedicated base exists={BASE.exists()}")
    log(f"WP02 write-block: {ev['summary']['passed']}/{ev['summary']['operations']} PASS, "
        f"formal {ev['summary']['formal_blocked']}/{ev['summary']['formal_probes']} blocked, "
        f"all_ok={ok_all}")
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "wp02-write-block.out").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        raise SystemExit(child_main(sys.argv[2:]))
    raise SystemExit(main())
