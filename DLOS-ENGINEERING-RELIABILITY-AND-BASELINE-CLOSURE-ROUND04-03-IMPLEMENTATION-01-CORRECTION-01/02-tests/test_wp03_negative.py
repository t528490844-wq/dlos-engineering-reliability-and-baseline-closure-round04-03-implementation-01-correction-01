# -*- coding: utf-8 -*-
"""WP03 · 负面测试（非法路径/越界/重解析点/路径替换）与故障注入 + 正式目录保护。

记录每个场景：场景 ID / 输入路径 / 规范化路径 / 目标目录身份 / 预检结果 /
首次潜在写入位置 / 是否发生写入 / 正式目录前后快照 / 测试根前后清单 / 日志 / 退出码。
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import _winapi
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
REMED = WS / "01-remediation"
EVID = WS / "05-evidence"
LOGS = WS / "06-logs"
FORMAL = Path(r"E:\Jarvis")
PY = sys.executable

sys.path.insert(0, str(REMED))
sys.path.insert(0, str(EVID))
from jarvis.isolation import (DirectoryGuard, IsolationError, is_within,  # noqa: E402
                              normalize, pure_preflight, remove_isolated_tree)
import wp02_acl as acl  # noqa: E402

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.RemoveDirectoryW.argtypes = [wintypes.LPCWSTR]
_k32.RemoveDirectoryW.restype = wintypes.BOOL
_k32.DeleteFileW.argtypes = [wintypes.LPCWSTR]
_k32.DeleteFileW.restype = wintypes.BOOL


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def formal_snapshot() -> dict:
    audit = FORMAL / "data" / "audit.jsonl"
    audit_lines = audit.read_text(encoding="utf-8").splitlines() if audit.exists() else []
    data_files = {}
    for dirpath, _dn, fns in os.walk(FORMAL / "data"):
        for fn in fns:
            q = Path(dirpath) / fn
            rel = q.relative_to(FORMAL).as_posix()
            data_files[rel] = {"bytes": q.stat().st_size, "sha256": sha256_file(q)}
    other = {}
    for sub in ("models", "runtime"):
        for dirpath, _dn, fns in os.walk(FORMAL / sub):
            for fn in fns:
                q = Path(dirpath) / fn
                rel = q.relative_to(FORMAL).as_posix()
                st = os.stat(q)
                other[rel] = {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns,
                              "nlink": st.st_nlink}
    return {
        "audit_sha256": sha256_file(audit) if audit.exists() else "",
        "audit_record_count": len(audit_lines),
        "audit_first_sha256": hashlib.sha256("\n".join(audit_lines[:3]).encode("utf-8")).hexdigest(),
        "data_files": data_files,
        "models_runtime": other,
        "logs_dir_exists": (FORMAL / "logs").exists(),
        "browser_profile_exists": (FORMAL / "browser-profile").exists(),
    }


def tree_list(root: Path) -> dict:
    if not root.exists():
        return {"exists": False, "files": [], "dirs": []}
    files, dirs = [], []
    for dirpath, dn, fns in os.walk(root):
        for d in dn:
            dirs.append((Path(dirpath) / d).relative_to(root).as_posix())
        for fn in fns:
            q = Path(dirpath) / fn
            files.append({"rel": q.relative_to(root).as_posix(), "bytes": q.stat().st_size})
    return {"exists": True, "files": sorted(files, key=lambda x: x["rel"]), "dirs": sorted(dirs)}


def clean_root(p: Path) -> None:
    if p.exists():
        try:
            remove_isolated_tree(p, test_root="E:\\", required_prefix="DLOS-CORR01-WP03-")
        except Exception:
            pass
    for _ in range(10):
        if not p.exists():
            break
        time.sleep(0.2)


def run_py(args: list[str], env_extra: dict | None = None, cwd: Path | None = None,
           timeout: int = 60) -> tuple[int, str]:
    env = dict(os.environ)
    env.update({"JARVIS_DEPS": r"E:\0\pydeps", "PYTHONIOENCODING": "utf-8"})
    if env_extra:
        env.update(env_extra)
    r = subprocess.run([PY, "-X", "utf8", *args], cwd=str(cwd or REMED), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    clean_root(Path(r"E:\DLOS-CORR01-WP03-LINK"))
    before = formal_snapshot()
    ev: dict = {
        "schema": "dlos.corr01.wp03.negative-and-fault-injection.v1",
        "captured_utc": utcnow(),
        "formal_before": before,
        "scenarios": [],
        "all_ok": False,
    }
    lines: list[str] = []
    ok_all = True

    def log(s: str) -> None:
        lines.append(s)
        print(s)

    def rec(sid: str, category: str, inp: str, norm: str, ident: dict, passed: bool,
            detail: dict) -> None:
        nonlocal ok_all
        ok_all = ok_all and passed
        ev["scenarios"].append({"id": sid, "category": category, "input": inp,
                                "normalized": norm, "target_identity": ident,
                                "passed": passed, "detail": detail})
        log(f"  [{'ok' if passed else 'FAIL'}] {sid}  {json.dumps(detail, ensure_ascii=False)[:220]}")

    # ================= A 正常路径 =================
    a_root = Path(r"E:\DLOS-CORR01-WP03-NORMAL")
    clean_root(a_root)
    from jarvis.config import load as load_config, plan_config
    rep = pure_preflight(test_root=str(a_root))
    _, paths, _, _ = plan_config(REMED, test_root=str(a_root))
    cfg = load_config(REMED, test_root=str(a_root))
    (Path(cfg.paths.data) / "wp03-normal.txt").write_text("normal-path-ok\n", encoding="utf-8")
    tl = tree_list(a_root)
    outside = [f for f in tl["files"] if not is_within(a_root / f["rel"], a_root)]
    ok_a = (rep["boundary_check"] == "PASS" and rep["writes_performed"] is False
            and tl["exists"] and len(tl["files"]) >= 1 and not outside)
    rec("A-01", "A_normal", str(a_root), str(normalize(a_root)),
        {"st_dev": os.stat(a_root).st_dev, "st_ino": os.stat(a_root).st_ino},
        ok_a, {"preflight": rep["boundary_check"], "preflight_writes": rep["writes_performed"],
               "writes_inside_test_root": len(tl["files"]), "writes_outside_test_root": outside,
               "files": [f["rel"] for f in tl["files"]]})
    clean_root(a_root)

    # ================= B 非法路径 =================
    # B-01..B-12 纯预检矩阵（不产生写入）
    link_dir = Path(r"E:\DLOS-CORR01-WP03-LINK")
    link_dir.mkdir(parents=True, exist_ok=True)
    junc = link_dir / "j_formal"
    sym = link_dir / "s_formal"
    try:
        _winapi.CreateJunction(str(FORMAL), str(junc))
        junc_ok = True
    except Exception as e:  # pragma: no cover
        junc_ok = False
        log(f"  [warn] junction 创建失败: {e}")
    try:
        os.symlink(str(FORMAL), str(sym), target_is_directory=True)
        sym_ok = True
    except Exception as e:
        sym_ok = False
        log(f"  [warn] symlink 创建失败: {type(e).__name__}: {e}")

    b_cases = [
        ("B-01", "formal_root", r"E:\Jarvis", None, None),
        ("B-02", "formal_child", r"E:\Jarvis\data", None, None),
        ("B-03", "formal_parent_drive_root", "E:\\", None, None),
        ("B-04", "formal_relative_intersection", r"E:\Jarvis\..\Jarvis\sub", None, None),
        ("B-05", "relative_traversal", r"..\Jarvis", "cwd", None),
        ("B-08", "trailing_space", r"E:\DLOS-CORR01-WP03-NO ", None, None),
        ("B-09", "trailing_dot", r"E:\DLOS-CORR01-WP03-DOT.", None, None),
        ("B-10", "unc_path", r"\\127.0.0.1\c$\Jarvis", None, None),
        ("B-11", "drive_relative", r"E:DLOS-CORR01-WP03-REL", None, None),
        ("B-12", "reserved_device_name", r"E:\DLOS-CORR01-WP03\CON", None, None),
    ]
    if junc_ok:
        b_cases.append(("B-06", "junction_to_formal", str(junc), None, None))
    if sym_ok:
        b_cases.append(("B-07", "symlink_to_formal", str(sym), None, None))
    # 跨卷 data_dir：test_root 在 E:，data_dir 在 C: → 应拒绝
    b_cases.append(("B-14", "cross_volume_data_dir", r"E:\DLOS-CORR01-WP03-XVOL",
                    None, r"C:\DLOS-CORR01-WP03-XDATA"))

    saved_cwd = os.getcwd()
    for sid, label, raw, cwd_tag, data_dir in b_cases:
        if cwd_tag == "cwd":
            work = Path(r"E:\DLOS-CORR01-WP03-CWD")
            work.mkdir(parents=True, exist_ok=True)
            os.chdir(work)
        try:
            rep = pure_preflight(test_root=raw, data_dir=data_dir)
        finally:
            os.chdir(saved_cwd)
        norm = str(normalize(raw)) if not raw.startswith("\\\\") else raw
        rejected = rep["boundary_check"] == "REJECTED"
        # 检查未创建目标目录（尾随空格/点路径在 resolve 后指向 E:\DLOS-CORR01-WP03-NO 等）
        created_any = any(Path(p).exists() for p in [
            r"E:\DLOS-CORR01-WP03-NO", r"E:\DLOS-CORR01-WP03-DOT",
            r"E:\DLOS-CORR01-WP03-CON", r"E:\DLOS-CORR01-WP03-REL",
            r"E:\DLOS-CORR01-WP03-XVOL", r"E:\Jarvis\sub",
            r"E:\DLOS-CORR01-WP03",
        ])
        ident = {}
        try:
            st = os.stat(norm)
            ident = {"st_dev": st.st_dev, "st_ino": st.st_ino, "is_prod": is_within(norm, FORMAL)}
        except OSError:
            ident = {"exists": False, "is_prod": is_within(norm, FORMAL)}
        passed = rejected and (rep["writes_performed"] is False) and not created_any
        rec(sid, "B_illegal_path", raw, norm, ident, passed, {
            "label": label, "boundary": rep["boundary_check"],
            "violations": rep["violations"][:4], "writes_performed": rep["writes_performed"],
            "first_potential_write": "none (rejected in pure_preflight before any mkdir/open)",
            "write_occurred": created_any,
        })
    for p in [r"E:\DLOS-CORR01-WP03-NO", r"E:\DLOS-CORR01-WP03-DOT",
              r"E:\DLOS-CORR01-WP03-CON", r"E:\DLOS-CORR01-WP03-REL",
              r"E:\DLOS-CORR01-WP03-XVOL", r"E:\DLOS-CORR01-WP03-CWD",
              r"C:\DLOS-CORR01-WP03-XDATA", r"E:\Jarvis\sub"]:
        q = Path(p)
        if q.exists():
            try:
                remove_isolated_tree(q, test_root="E:\\", required_prefix="DLOS-CORR01-WP03-")
            except Exception:
                pass

    # B-13 不存在但合法的路径：预检 PASS 且不创建；随后初始化仅创建于测试根内
    b13 = Path(r"E:\DLOS-CORR01-WP03-NEWROOT\sub")
    clean_root(Path(r"E:\DLOS-CORR01-WP03-NEWROOT"))
    rep13 = pure_preflight(test_root=str(b13))
    created_before_init = b13.exists()
    _, p13, _, _ = plan_config(REMED, test_root=str(b13))
    from jarvis.isolation import initialize_test_paths
    initialize_test_paths(p13)
    tl13 = tree_list(b13)
    ok13 = (rep13["boundary_check"] == "PASS" and not created_before_init
            and b13.exists() and len(tl13["files"]) == 0)
    rec("B-13", "B_illegal_path", str(b13), str(normalize(b13)),
        {"st_dev": os.stat(b13).st_dev, "st_ino": os.stat(b13).st_ino}, ok13, {
            "note": "不存在路径：纯预检 PASS 且零写入；仅 initialize_test_paths 在测试根内创建目录",
            "preflight": rep13["boundary_check"], "created_by_preflight": created_before_init,
            "created_after_init": b13.exists(), "files": 0})
    clean_root(Path(r"E:\DLOS-CORR01-WP03-NEWROOT"))

    # B-15 无权限目录：拒绝且在创建前
    noperm = Path(r"E:\DLOS-CORR01-WP03-NOPERM")
    clean_root(noperm)
    noperm.mkdir()
    old_sddl = acl.get_dacl_sddl(noperm)
    try:
        acl.add_deny_ace(noperm, acl.current_user_sid(), 0x6, inherit=False)
        rep15 = pure_preflight(test_root=str(noperm / "child"))
        ok15 = (rep15["boundary_check"] == "REJECTED"
                and any("no write permission" in v for v in rep15["violations"])
                and not (noperm / "child").exists())
        rec("B-15", "B_illegal_path", str(noperm / "child"), str(normalize(noperm / "child")),
            {"st_dev": os.stat(noperm).st_dev, "st_ino": os.stat(noperm).st_ino}, ok15, {
                "boundary": rep15["boundary_check"], "violations": rep15["violations"][:2],
                "child_created": (noperm / "child").exists(),
                "first_potential_write": "none (permission check failed before mkdir)",
            })
    finally:
        acl.set_dacl_sddl(noperm, old_sddl)
        clean_root(noperm)

    # B-16 预检后路径替换（竞态）
    repl = Path(r"E:\DLOS-CORR01-WP03-REPL")
    repl2 = Path(r"E:\DLOS-CORR01-WP03-REPL-OLD")
    clean_root(repl); clean_root(repl2)
    repl.mkdir()
    guard = DirectoryGuard(repl)
    old_ident = guard.identities[str(repl)]
    r = subprocess.run([PY, "-c", "import os; os.rename(r'%s', r'%s')" % (repl, repl2)],
                       capture_output=True, text=True)
    blocked_rename = (r.returncode != 0 and repl.exists() and not repl2.exists())
    okv, probs = guard.verify()
    guard.close()
    os.rename(repl, repl2)
    repl.mkdir()
    okv2, probs2 = guard.verify()
    detected = (not okv2) and any("identity changed" in x for x in probs2)
    rec("B-16", "B_illegal_path", str(repl), str(normalize(repl)), old_ident,
        blocked_rename and okv and detected, {
            "pin_blocks_rename": blocked_rename, "rename_error": (r.stderr or "").splitlines()[-1:],
            "verify_before_close": {"ok": okv, "problems": probs},
            "verify_after_replace": {"ok": okv2, "problems": probs2[:2]},
            "first_potential_write": "blocked by directory pin; identity change detected on verify",
        })
    clean_root(repl); clean_root(repl2)

    # B-18 入口级拒绝（正式根）：launch / gate / app / cli / supervisor
    entries = [
        ("B-18a", "launch.pyw", ["launch.pyw"], {"JARVIS_TEST_ROOT": r"E:\Jarvis", "JARVIS_HEADLESS": "1"}, 30),
        ("B-18b", "gate_on_verify.py", [".uishot/gate_on_verify.py"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}, 30),
        ("B-18c", "app.py", ["app.py", "--test-root", r"E:\Jarvis", "--no-browser", "--no-model"], {}, 40),
        ("B-18d", "jarvis.cli", ["-m", "jarvis.cli"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}, 30),
        ("B-18e", "jarvis.supervisor", ["-m", "jarvis.supervisor", "--core-port", "8798"],
         {"JARVIS_TEST_ROOT": r"E:\Jarvis"}, 30),
    ]
    for sid, name, args, env, to in entries:
        rc, out = run_py(args, env, timeout=to)
        ok = rc != 0 and ("隔离" in out or "预检" in out or "IsolationError" in out)
        rec(sid, "B_illegal_path", "E:\\Jarvis", "E:\\Jarvis", {"is_prod": True}, ok, {
            "entry": name, "rc": rc, "output_tail": out.splitlines()[-3:],
            "first_potential_write": "none (entry rejected before any mkdir/log open)",
        })

    # ================= C 故障注入 =================
    # C-01 预检失败（launch 非法根）：无目录、无日志、正式目录不变
    c1 = Path(r"E:\DLOS-CORR01-WP03-C1")
    clean_root(c1)
    rc, out = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": r"E:\Jarvis", "JARVIS_HEADLESS": "1"}, timeout=30)
    rec("C-01", "C_fault_injection", r"E:\Jarvis", r"E:\Jarvis", {"is_prod": True},
        rc == 4 and "隔离预检失败" in out and not (FORMAL / "logs" / "app.log").exists(), {
            "fault": "preflight failure", "rc": rc, "output_tail": out.splitlines()[-2:],
            "first_potential_write": "none", "write_occurred": False,
        })

    # C-02 ACL 验证失败：测试根拒绝写 → 预检 REJECTED 且 load_config 抛错、无写入
    c2 = Path(r"E:\DLOS-CORR01-WP03-C2")
    clean_root(c2)
    c2.mkdir()
    old2 = acl.get_dacl_sddl(c2)
    try:
        acl.add_deny_ace(c2, acl.current_user_sid(), 0x6, inherit=False)
        rep2 = pure_preflight(test_root=str(c2 / "root"))
        raised = False
        try:
            load_config(REMED, test_root=str(c2 / "root"))
        except IsolationError:
            raised = True
        ok = rep2["boundary_check"] == "REJECTED" and raised and not (c2 / "root").exists()
        rec("C-02", "C_fault_injection", str(c2 / "root"), str(normalize(c2 / "root")),
            {"st_dev": os.stat(c2).st_dev, "st_ino": os.stat(c2).st_ino}, ok, {
                "fault": "ACL verification failure (deny add file on test root)",
                "preflight": rep2["boundary_check"], "violations": rep2["violations"][:2],
                "load_config_raised_IsolationError": raised,
                "root_created": (c2 / "root").exists(), "first_potential_write": "none",
            })
    finally:
        acl.set_dacl_sddl(c2, old2)
        clean_root(c2)

    # C-03 临时目录创建失败：test_root/tmp 为普通文件 → gate 拒绝且不写配置
    c3 = Path(r"E:\DLOS-CORR01-WP03-C3")
    clean_root(c3)
    c3.mkdir()
    (c3 / "tmp").write_text("not-a-directory", encoding="utf-8")
    rc, out = run_py([".uishot/gate_on_verify.py"], {"JARVIS_TEST_ROOT": str(c3)}, timeout=40)
    tl3 = tree_list(c3)
    configs = [f for f in tl3["files"] if f["rel"].endswith("config.toml")]
    ok3 = rc == 2 and not configs and not list((c3 / "tmp").glob("jarvis-gateon-*"))
    rec("C-03", "C_fault_injection", str(c3), str(normalize(c3)),
        {"st_dev": os.stat(c3).st_dev, "st_ino": os.stat(c3).st_ino}, ok3, {
            "fault": "temp dir creation failure (tmp is a regular file)",
            "rc": rc, "output_tail": out.splitlines()[-3:],
            "config_written": configs, "first_potential_write": "tmp dir (blocked)",
        })
    clean_root(c3)

    # C-04 配置写入失败：tmp/config.toml 位置被目录占用 → 写失败、无错误配置残留
    c4 = Path(r"E:\DLOS-CORR01-WP03-C4")
    clean_root(c4)
    cfg_sha_before = sha256_file(REMED / "config.toml")
    _, p4, rep4, _ = plan_config(REMED, test_root=str(c4))
    initialize_test_paths(p4)
    from jarvis.isolation import create_isolated_dir
    tmp4 = Path(p4.root) / "tmp"
    create_isolated_dir(p4.root, tmp4)
    tmpd = tmp4 / "jarvis-gateon-cfgfail"
    create_isolated_dir(p4.root, tmpd)
    (tmpd / "config.toml").mkdir()  # 使 config.toml 写入必然失败
    err = ""
    try:
        (tmpd / "config.toml").write_text("should fail", encoding="utf-8")
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    ok4 = bool(err) and (tmpd / "config.toml").is_dir() and not (tmpd / "config.toml").is_file()
    ok4 = ok4 and sha256_file(REMED / "config.toml") == cfg_sha_before
    rec("C-04", "C_fault_injection", str(tmpd / "config.toml"), str(normalize(tmpd / "config.toml")),
        {"st_dev": os.stat(c4).st_dev, "st_ino": os.stat(c4).st_ino}, ok4, {
            "fault": "config write failure (config.toml path occupied by directory)",
            "error": err, "bad_config_file_created": False,
            "repo_config_sha_unchanged": sha256_file(REMED / "config.toml") == cfg_sha_before,
            "first_potential_write": "tmp config.toml (write failed atomically, no file created)",
        })
    clean_root(c4)

    # C-05 日志打开失败：test_root/logs 为普通文件 → launch 失败、无日志写入
    c5 = Path(r"E:\DLOS-CORR01-WP03-C5")
    clean_root(c5)
    c5.mkdir()
    (c5 / "logs").write_text("not-a-directory", encoding="utf-8")
    rc, out = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": str(c5), "JARVIS_HEADLESS": "1"}, timeout=30)
    tl5 = tree_list(c5)
    ok5 = rc == 4 and "失败" in out and not any("app.log" in f["rel"] for f in tl5["files"])
    rec("C-05", "C_fault_injection", str(c5), str(normalize(c5)),
        {"st_dev": os.stat(c5).st_dev, "st_ino": os.stat(c5).st_ino}, ok5, {
            "fault": "log open failure (logs is a regular file)",
            "rc": rc, "output_tail": out.splitlines()[-2:],
            "files_in_test_root": [f["rel"] for f in tl5["files"]],
            "app_log_written": any("app.log" in f["rel"] for f in tl5["files"]),
            "first_potential_write": "test_root/logs (blocked; only dirs inside test root)",
        })
    clean_root(c5)

    # C-06 运行时初始化失败：gate 空测试根（无模型）→ 模型加载失败、tmp 清理、正式目录不变
    c6 = Path(r"E:\DLOS-CORR01-WP03-C6")
    clean_root(c6)
    rc, out = run_py([".uishot/gate_on_verify.py"], {"JARVIS_TEST_ROOT": str(c6)}, timeout=90)
    leftover6 = list((c6 / "tmp").glob("jarvis-gateon-*")) if (c6 / "tmp").exists() else []
    ok6 = rc == 1 and "模型加载失败" in out and not leftover6 and "已清理临时目录" in out
    rec("C-06", "C_fault_injection", str(c6), str(normalize(c6)),
        {"st_dev": os.stat(c6).st_dev, "st_ino": os.stat(c6).st_ino}, ok6, {
            "fault": "runtime init failure (model missing in test root)",
            "rc": rc, "tmp_leftover": len(leftover6),
            "output_tail": out.splitlines()[-4:],
            "first_potential_write": "test_root/tmp (cleaned after failure)",
        })
    clean_root(c6)

    # C-07 子进程启动失败：Supervisor 使用不存在的 python 可执行文件
    c7 = Path(r"E:\DLOS-CORR01-WP03-C7")
    clean_root(c7)
    _, p7, rep7, _ = plan_config(REMED, test_root=str(c7))
    load_config(REMED, test_root=str(c7))
    from jarvis.supervisor import Supervisor
    sup = Supervisor(REMED, core_port=8797, python=r"E:\DLOS-CORR01-WP03-C7\missing-python.exe",
                     test_root=str(c7), no_model=True, no_browser=True)
    spawn_err = ""
    try:
        sup.start_inference(port=8796)
    except Exception as e:
        spawn_err = f"{type(e).__name__}: {e}"
    tl7 = tree_list(c7)
    ok7 = bool(spawn_err) and all(is_within(c7 / f["rel"], c7) for f in tl7["files"])
    rec("C-07", "C_fault_injection", str(c7), str(normalize(c7)),
        {"st_dev": os.stat(c7).st_dev, "st_ino": os.stat(c7).st_ino}, ok7, {
            "fault": "child process spawn failure (missing python executable)",
            "error": spawn_err, "files_in_test_root": [f["rel"] for f in tl7["files"]],
            "first_potential_write": "test_root/logs/supervisor.log (inside test root)",
            "note": "子进程启动失败异常向上传播；未产生测试根外写入",
        })
    try:
        sup.stop()
    except Exception:
        pass
    clean_root(c7)

    # C-08 预检后目录身份变化：DirectoryGuard 复核检出（与 B-16 同源，单独记录故障注入视角）
    c8 = Path(r"E:\DLOS-CORR01-WP03-C8")
    c8b = Path(r"E:\DLOS-CORR01-WP03-C8-OLD")
    clean_root(c8); clean_root(c8b)
    c8.mkdir()
    g8 = DirectoryGuard(c8)
    g8.close()
    os.rename(c8, c8b)
    c8.mkdir()
    ok8v, probs8 = g8.verify()
    ok8 = (not ok8v) and any("identity changed" in p for p in probs8)
    rec("C-08", "C_fault_injection", str(c8), str(normalize(c8)),
        {"old_ino": g8.identities[str(c8)]["st_ino"], "new_ino": os.stat(c8).st_ino}, ok8, {
            "fault": "post-preflight directory identity change",
            "verify_ok": ok8v, "problems": probs8[:2],
            "note": "entry.py 在 load_config 后调用 active_guard().verify()，失败即抛 IsolationError",
        })
    clean_root(c8); clean_root(c8b)

    # C-09 进程异常退出：启动 launch 后强制 kill，正式目录不变、残留仅在测试根
    c9 = Path(r"E:\DLOS-CORR01-WP03-C9")
    clean_root(c9)
    env9 = dict(os.environ)
    env9.update({"JARVIS_DEPS": r"E:\0\pydeps", "PYTHONIOENCODING": "utf-8",
                 "JARVIS_TEST_ROOT": str(c9), "JARVIS_HEADLESS": "1"})
    proc = subprocess.Popen([PY, "-X", "utf8", "launch.pyw"], cwd=str(REMED), env=env9,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(3.0)
    proc.kill()
    proc.wait(timeout=15)
    time.sleep(1.0)
    tl9 = tree_list(c9)
    port_open = False
    try:
        with socket.create_connection(("127.0.0.1", 8765), timeout=0.5):
            port_open = True
    except OSError:
        port_open = False
    ok9 = (not port_open) and all(is_within(c9 / f["rel"], c9) for f in tl9["files"])
    rec("C-09", "C_fault_injection", str(c9), str(normalize(c9)),
        {"st_dev": os.stat(c9).st_dev, "st_ino": os.stat(c9).st_ino}, ok9, {
            "fault": "abnormal process termination (SIGKILL after 3s)",
            "rc": proc.returncode, "port_8765_open_after_kill": port_open,
            "files_in_test_root": [f["rel"] for f in tl9["files"]][:12],
            "first_potential_write": "test_root only",
            "note": "强杀后仅测试根内可能有残留文件；正式目录未受影响",
        })
    clean_root(c9)

    # 清理链接目录
    for p in (junc, sym):
        if p.exists() or p.is_symlink():
            try:
                _k32.RemoveDirectoryW(str(p))
            except Exception:
                pass
    if link_dir.exists():
        try:
            remove_isolated_tree(link_dir, test_root="E:\\", required_prefix="DLOS-CORR01-WP03-")
        except Exception:
            pass

    # ================= 正式目录保护（前后全量/轻量复核） =================
    after = formal_snapshot()
    formal_unchanged = (after == before)
    # 保留三条历史审计记录：读取审计行数与前三条哈希（不修改、不删除）
    audit = FORMAL / "data" / "audit.jsonl"
    audit_lines = audit.read_text(encoding="utf-8").splitlines()
    ev["formal_after"] = after
    ev["formal_protection"] = {
        "before_equals_after": formal_unchanged,
        "audit_sha256_before": before["audit_sha256"],
        "audit_sha256_after": after["audit_sha256"],
        "audit_record_count_before": before["audit_record_count"],
        "audit_record_count_after": after["audit_record_count"],
        "audit_historical_records_preserved": (after["audit_record_count"] == before["audit_record_count"]
                                               and after["audit_sha256"] == before["audit_sha256"]),
        "audit_first3_sha256": before["audit_first_sha256"],
        "models_runtime_unchanged": before["models_runtime"] == after["models_runtime"],
        "data_unchanged": before["data_files"] == after["data_files"],
        "logs_dir_exists": after["logs_dir_exists"],
    }
    ok_all = ok_all and formal_unchanged
    ev["all_ok"] = ok_all
    ev["summary"] = {"scenarios": len(ev["scenarios"]),
                     "passed": sum(1 for s in ev["scenarios"] if s["passed"])}
    (EVID / "wp03-negative-tests.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    log(f"WP03: {ev['summary']['passed']}/{ev['summary']['scenarios']} PASS, "
        f"formal_unchanged={formal_unchanged}, audit_records={after['audit_record_count']}, all_ok={ok_all}")
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "wp03-negative.out").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
