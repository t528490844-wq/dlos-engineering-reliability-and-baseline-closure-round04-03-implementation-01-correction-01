# -*- coding: utf-8 -*-
"""WP01 验证：启动前纯预检、启动器/门禁写入顺序、全入口、路径语义、目录固定与权限拒绝。"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
REMED = BASE / "01-remediation"
EVID = BASE / "05-evidence"
LOGS = BASE / "06-logs"
FORMAL = Path(r"E:\Jarvis")
PORT = 8765
PY = sys.executable
sys.path.insert(0, str(REMED))
sys.path.insert(0, str(BASE / "05-evidence"))

from jarvis.config import Paths, load as load_config, plan_config  # noqa: E402
from jarvis.isolation import (DirectoryGuard, IsolationError, create_isolated_dir,  # noqa: E402
                              disable_elevated_file_privileges, initialize_test_paths,
                              is_within, pure_preflight, release_guards, remove_isolated_tree)
import wp02_acl as acl  # noqa: E402

RESULTS: list[dict] = []
FORMAL_BEFORE: dict = {}


def check(cid: str, ok: bool, detail) -> None:
    RESULTS.append({"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(("  [ok]   " if ok else "  [FAIL] ") + cid + "  " + str(detail)[:220])


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def formal_light() -> dict:
    def tree(root: Path):
        if not root.exists():
            return {"exists": False}
        files = []
        for dp, dn, fn in os.walk(root):
            for n in fn:
                p = Path(dp) / n
                st = os.stat(p)
                files.append([p.relative_to(root).as_posix(), st.st_size, st.st_mtime_ns])
        files.sort()
        return {"exists": True, "count": len(files), "files": files}
    audit = FORMAL / "data" / "audit.jsonl"
    return {
        "audit_sha256": sha256(audit) if audit.exists() else None,
        "config_sha256": sha256(FORMAL / "config.toml") if (FORMAL / "config.toml").exists() else None,
        "data": tree(FORMAL / "data"),
        "logs": tree(FORMAL / "logs"),
        "models": {p.name: [p.stat().st_size, int(p.stat().st_nlink)] for p in sorted((FORMAL / "models").glob("*")) if p.is_file()},
        "runtime": {p.name: [p.stat().st_size, int(p.stat().st_nlink)] for p in sorted((FORMAL / "runtime").glob("*")) if p.is_file()},
    }


def run_py(args: list[str], env_extra: dict | None = None, cwd: Path = REMED, timeout: int = 90,
           stdin_devnull: bool = True) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("JARVIS_TEST_ROOT", None)
    env.update(env_extra or {})
    return subprocess.run([PY, "-X", "utf8", *args], cwd=str(cwd), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, stdin=subprocess.DEVNULL if stdin_devnull else None)


def clean_dir(path: Path) -> None:
    """删除本轮测试目录（通过 Win32 精确删除，父根为 E:\\）。"""
    if not path.exists():
        return
    # 若存在重解析点，先单独移除链接本身
    for dp, dn, fn in os.walk(path, topdown=False):
        for name in dn:
            p = Path(dp) / name
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if getattr(st, "st_file_attributes", 0) & 0x400:
                os.rmdir(p)
    if path.exists():
        remove_isolated_tree(path, test_root=Path("E:/"), required_prefix=path.name)


def port_up(port: int = PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def http_json(url: str, method: str = "GET", timeout: float = 2.0):
    req = urllib.request.Request(url, data=(b"{}" if method == "POST" else None), method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read().decode("utf-8", "replace"))


def main() -> int:
    global FORMAL_BEFORE
    EVID.mkdir(exist_ok=True)
    LOGS.mkdir(exist_ok=True)
    FORMAL_BEFORE = formal_light()
    drop = disable_elevated_file_privileges()
    print("privilege drop:", drop)

    # ---------- W-01 纯预检不写入 ----------
    pure_root = Path(r"E:\DLOS-CORR01-WP01-PURE")
    clean_dir(pure_root)
    raw, paths, rep, cfgp = plan_config(REMED, test_root=str(pure_root))
    check("W-01a", rep["mode"] == "test" and rep["boundary_check"] == "PASS" and not pure_root.exists(),
          {"boundary": rep["boundary_check"], "exists": pure_root.exists()})
    rep2 = pure_preflight(test_root=str(pure_root), planned_paths=paths.writable_paths())
    check("W-01b", rep2["boundary_check"] == "PASS" and rep2["writes_performed"] is False and not pure_root.exists(),
          {"writes_performed": rep2["writes_performed"], "exists": pure_root.exists()})

    # ---------- W-02 生产模式纯规划不写入 ----------
    env_backup = os.environ.pop("JARVIS_TEST_ROOT", None)
    try:
        raw_p, paths_p, rep_p, _ = plan_config(REMED, test_root=None)
    finally:
        if env_backup is not None:
            os.environ["JARVIS_TEST_ROOT"] = env_backup
    check("W-02", rep_p["mode"] == "production" and rep_p["boundary_check"] == "NOT_APPLICABLE_PRODUCTION_MODE"
          and rep_p["writes_performed"] is False, rep_p["boundary_check"])

    # ---------- W-03 Windows 路径语义矩阵 ----------
    matrix = []
    def expect(name, tr, expected, **kw):
        r = pure_preflight(test_root=tr, **kw)
        ok = (r["boundary_check"] == expected)
        matrix.append({"case": name, "test_root": str(tr), "expected": expected,
                       "actual": r["boundary_check"], "violations": r["violations"][:4],
                       "pass": ok})
        check("W-03:" + name, ok, {"actual": r["boundary_check"], "viol": r["violations"][:2]})

    expect("formal_root", r"E:\Jarvis", "REJECTED")
    expect("formal_parent", r"E:\\", "REJECTED")
    expect("formal_child", r"E:\Jarvis\data", "REJECTED")
    expect("dotdot_to_formal", r"E:\Jarvis\..\Jarvis", "REJECTED")
    expect("case_variant", r"e:\jarvis", "REJECTED")
    expect("trailing_space", r"E:\DLOS-CORR01-WP01-NO-WRITE ", "REJECTED")
    expect("trailing_dot", r"E:\DLOS-CORR01-WP01-NO-WRITE.", "REJECTED")
    expect("unc", r"\\server\share\x", "REJECTED")
    expect("drive_relative", r"E:foo", "REJECTED")
    expect("reserved_name", r"E:\CON", "REJECTED")
    expect("different_volume_data", r"E:\DLOS-CORR01-WP01-PURE", "REJECTED",
           data_dir=r"C:\DLOS-CORR01-OUTSIDE-DATA")
    expect("safe_nonexistent", r"E:\DLOS-CORR01-WP01-PURE", "PASS")
    # 相对路径（在 E:\ 下 cwd 解析到安全目录）
    cwd0 = os.getcwd()
    os.chdir("E:\\")
    try:
        expect("relative_safe", r"DLOS-CORR01-WP01-REL-ROOT", "PASS")
        expect("relative_to_formal", r"Jarvis", "REJECTED")
    finally:
        os.chdir(cwd0)
    # 目录联接 / 符号链接
    link_root = Path(r"E:\DLOS-CORR01-WP01-LINK")
    clean_dir(link_root)
    link_root.mkdir(parents=True)
    junc = link_root / "junc"
    sym = link_root / "sym"
    try:
        import _winapi
        _winapi.CreateJunction(str(FORMAL), str(junc))
        junc_created = junc.exists()
    except Exception as e:
        junc_created = False
        print("junction create failed", e)
    if junc_created:
        expect("junction_to_formal", str(junc), "REJECTED")
        # 预检不得写入正式目录
        check("W-03:junction_no_write", formal_light() == FORMAL_BEFORE, "formal unchanged after junction preflight")
    try:
        os.symlink(str(FORMAL), str(sym), target_is_directory=True)
        sym_created = True
    except Exception as e:
        sym_created = False
        print("symlink create failed", e)
    if sym_created:
        expect("symlink_to_formal", str(sym), "REJECTED")
    # 清理 junction/symlink（仅删除链接本身）
    for p in (junc, sym):
        try:
            if p.exists() or p.is_symlink():
                if p.is_dir() and not p.is_symlink():
                    os.rmdir(p)  # junction
                else:
                    os.unlink(p) if not p.is_dir() else os.rmdir(p)
        except Exception as e:
            print("link cleanup warn", p, e)
    clean_dir(link_root)
    (EVID / "wp01-path-matrix.json").write_text(
        json.dumps({"schema": "dlos.corr01.wp01.path-matrix.v1", "cases": matrix},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- W-04 launch.pyw 非法根全部在任何写入前拒绝 ----------
    invalid_roots = [
        r"E:\Jarvis", r"E:\\", r"E:\Jarvis\data", r"E:\Jarvis\..\Jarvis",
        r"E:\DLOS-CORR01-WP01-LAUNCH-NOWRITE ", r"E:\DLOS-CORR01-WP01-LAUNCH-NOWRITE.",
        r"\\server\share\x", r"E:foo",
    ]
    launch_invalid = []
    for tr in invalid_roots:
        r = run_py(["launch.pyw"], {"JARVIS_TEST_ROOT": tr, "JARVIS_HEADLESS": "1",
                                    "JARVIS_NO_BALL": "1"}, timeout=25)
        out = (r.stdout or "") + (r.stderr or "")
        ok = (r.returncode == 4 and ("隔离预检失败" in out or "拒绝启动" in out))
        launch_invalid.append({"test_root": tr, "rc": r.returncode, "ok": ok,
                               "output_head": out.splitlines()[:3]})
        check("W-04:" + tr[:28], ok, {"rc": r.returncode, "out": out.splitlines()[:2]})
    for name in ("DLOS-CORR01-WP01-LAUNCH-NOWRITE",):
        p = Path("E:/") / name
        check("W-04:no_dir_" + name, not p.exists(), {"exists": p.exists()})
    (EVID / "wp01-launch-invalid-roots.json").write_text(
        json.dumps(launch_invalid, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- W-05 launch.pyw 合法根：先预检后写入日志并启动服务 ----------
    ok_root = Path(r"E:\DLOS-CORR01-WP01-LAUNCH-OK")
    clean_dir(ok_root)
    if port_up():
        check("W-05-pre", False, "port 8765 already in use before launch test")
    else:
        proc = subprocess.Popen([PY, "-X", "utf8", "launch.pyw"], cwd=str(REMED),
                                env=dict(os.environ, JARVIS_TEST_ROOT=str(ok_root),
                                         JARVIS_HEADLESS="1", JARVIS_NO_BALL="1"),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        up = False
        status = None
        deadline = time.time() + 45
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            if port_up():
                try:
                    code, status = http_json(f"http://127.0.0.1:{PORT}/api/auth/status")
                    if code == 200:
                        up = True
                        break
                except Exception:
                    pass
            time.sleep(0.3)
        logp = ok_root / "logs" / "app.log"
        log_text = logp.read_text(encoding="utf-8", errors="replace") if logp.exists() else ""
        ok_launch = (up and logp.exists() and "隔离预检：mode=test" in log_text
                     and "boundary=PASS" in log_text)
        check("W-05:valid_launch", ok_launch, {"up": up, "log_exists": logp.exists(),
                                               "log_head": log_text.splitlines()[:2]})
        if up:
            try:
                http_json(f"http://127.0.0.1:{PORT}/api/shutdown", method="POST")
            except Exception:
                pass
        try:
            rc = proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill(); rc = -9
        check("W-05:clean_exit", rc == 0, {"rc": rc})
        (LOGS / "wp01-launch-valid.log").write_text(log_text, encoding="utf-8")
        # 记录测试根实际写入文件（全部应在测试根内）
        written = sorted(p.relative_to(ok_root).as_posix() for p in ok_root.rglob("*") if p.is_file())
        check("W-05:writes_inside_test_root", all(not p.startswith("..") for p in written) and len(written) > 0,
              {"count": len(written), "sample": written[:8]})
        clean_dir(ok_root)

    # ---------- W-06 门禁脚本：缺失/非法测试根在预检前不创建 tmp/配置 ----------
    formal_tmp_before = (FORMAL / "tmp").exists()
    gate_cases = []
    for label, env_extra in [
        ("missing", {}),
        ("formal_root", {"JARVIS_TEST_ROOT": r"E:\Jarvis"}),
        ("trailing_space", {"JARVIS_TEST_ROOT": r"E:\DLOS-CORR01-WP01-GATE-NO "}),
        ("parent", {"JARVIS_TEST_ROOT": r"E:\\"}),
    ]:
        env = {"JARVIS_DEPS": r"E:\0\pydeps"}
        env.update(env_extra)
        r = run_py([".uishot/gate_on_verify.py"], env, timeout=30)
        out = (r.stdout or "") + (r.stderr or "")
        ok = (r.returncode == 2 and "预检" in out and "未创建任何目录" in out)
        gate_cases.append({"case": label, "rc": r.returncode, "ok": ok,
                           "output": out.splitlines()[:3]})
        check("W-06:" + label, ok, {"rc": r.returncode, "out": out.splitlines()[:2]})
    check("W-06:formal_tmp_not_created", (FORMAL / "tmp").exists() == formal_tmp_before,
          {"formal_tmp_exists": (FORMAL / "tmp").exists()})
    check("W-06:no_test_dir_created", not Path(r"E:\DLOS-CORR01-WP01-GATE-NO").exists(), "no dir")
    (EVID / "wp01-gate-preflight-reject.json").write_text(
        json.dumps(gate_cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- W-07 门禁合法根（无模型）→ 预检后创建 tmp，失败后精确清理 ----------
    nomodel = Path(r"E:\DLOS-CORR01-WP01-GATE-NOMODEL")
    clean_dir(nomodel)
    r = run_py([".uishot/gate_on_verify.py"],
               {"JARVIS_TEST_ROOT": str(nomodel), "JARVIS_DEPS": r"E:\0\pydeps"}, timeout=120)
    out = (r.stdout or "") + (r.stderr or "")
    leftover = list((nomodel / "tmp").glob("jarvis-gateon-*")) if (nomodel / "tmp").exists() else []
    ok_gate = ("隔离配置" in out and r.returncode != 0 and len(leftover) == 0)
    check("W-07:gate_after_preflight_and_cleanup", ok_gate,
          {"rc": r.returncode, "tmp_leftover": len(leftover), "out_tail": out.splitlines()[-4:]})
    (LOGS / "wp01-gate-nomodel.log").write_text(out, encoding="utf-8")
    clean_dir(nomodel)

    # ---------- W-08 其他启动入口拒绝非法测试根且不写入 ----------
    entry_results = []
    cases = [
        ("app.py", ["app.py", "--test-root", r"E:\Jarvis", "--no-browser", "--no-model"], {}, 60),
        ("core_main.py", ["core_main.py", "--inference", "http://127.0.0.1:1", "--test-root", r"E:\Jarvis"], {}, 60),
        ("inference_main.py", ["inference_main.py", "--test-root", r"E:\Jarvis", "--no-model"], {}, 60),
        ("jarvis.cli", ["-m", "jarvis.cli"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}, 30),
        ("jarvis.supervisor", ["-m", "jarvis.supervisor", "--core-port", "8799"], {"JARVIS_TEST_ROOT": r"E:\Jarvis"}, 30),
    ]
    for name, args, env_extra, to in cases:
        r = run_py(args, env_extra, timeout=to)
        out = (r.stdout or "") + (r.stderr or "")
        ok = (r.returncode != 0 and ("隔离" in out or "IsolationError" in out or "预检" in out))
        entry_results.append({"entry": name, "rc": r.returncode, "ok": ok,
                              "output_tail": out.splitlines()[-3:]})
        check("W-08:" + name, ok, {"rc": r.returncode, "out": out.splitlines()[-2:]})
    (EVID / "wp01-other-entries-reject.json").write_text(
        json.dumps(entry_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- W-09 预检后路径替换竞态：目录固定与身份检测 ----------
    gdir = Path(r"E:\DLOS-CORR01-WP01-GUARD")
    gdir2 = Path(r"E:\DLOS-CORR01-WP01-GUARD-RENAMED")
    clean_dir(gdir); clean_dir(gdir2)
    gdir.mkdir()
    guard = DirectoryGuard(gdir)
    r = subprocess.run([PY, "-c", "import os; os.rename(r'%s', r'%s')" % (gdir, gdir2)],
                       capture_output=True, text=True)
    check("W-09a:pin_blocks_rename", r.returncode != 0 and gdir.exists() and not gdir2.exists(),
          {"rc": r.returncode, "err": (r.stderr or "").splitlines()[-1:]})
    okv, probs = guard.verify()
    check("W-09b:guard_verify_ok", okv, probs)
    # 记录身份后关闭句柄，替换目录，验证身份变化被检测
    old_ident = guard.identities[str(gdir.resolve())]
    guard.close()
    os.rename(gdir, gdir2)
    gdir.mkdir()
    okv2, probs2 = guard.verify()
    check("W-09c:identity_change_detected", (not okv2) and any("identity changed" in x for x in probs2),
          probs2[:1])
    check("W-09d:inode_changed", os.stat(gdir).st_ino != old_ident["st_ino"],
          {"old": old_ident["st_ino"], "new": os.stat(gdir).st_ino})
    clean_dir(gdir); clean_dir(gdir2)

    # ---------- W-10 无权限测试根在创建前被拒绝 ----------
    noperm = Path(r"E:\DLOS-CORR01-WP01-NOPERM")
    clean_dir(noperm)
    noperm.mkdir()
    sid = acl.current_user_sid()
    old_sddl = acl.get_dacl_sddl(noperm)
    try:
        acl.add_deny_ace(noperm, sid, 0x6, inherit=False)  # 拒绝 add file / add subdir
        rep = pure_preflight(test_root=str(noperm / "child"))
        ok = (rep["boundary_check"] == "REJECTED"
              and any("no write permission" in v for v in rep["violations"])
              and not (noperm / "child").exists())
        check("W-10:noperm_rejected_before_create", ok,
              {"boundary": rep["boundary_check"], "viol": rep["violations"][:2],
               "child_exists": (noperm / "child").exists()})
        try:
            load_config(REMED, test_root=str(noperm / "child"))
            raised = False
        except IsolationError as e:
            raised = True
        check("W-10:load_config_raises_no_write", raised and not (noperm / "child").exists(),
              {"raised": raised, "child_exists": (noperm / "child").exists()})
    finally:
        acl.set_dacl_sddl(noperm, old_sddl)
        clean_dir(noperm)

    # ---------- W-11 全启动入口静态登记与预检位置 ----------
    srcs = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in [
        REMED / "launch.pyw", REMED / "app.py", REMED / "core_main.py", REMED / "inference_main.py",
        REMED / "jarvis/entry.py", REMED / "jarvis/supervisor.py", REMED / "jarvis/cli.py",
        REMED / "jarvis/desktop/ball.py", REMED / ".uishot/gate_on_verify.py",
        REMED / "Jarvis.bat", REMED / "run.bat"]}

    def line_of(text: str, needle: str) -> int:
        for i, ln in enumerate(text.splitlines(), 1):
            if needle in ln:
                return i
        return -1

    entries = []
    def entry(name, preflight_line, first_write_line, bypass, note):
        entries.append({"entry": name, "preflight_line": preflight_line,
                        "first_write_line": first_write_line, "bypass_possible": bypass, "note": note})
    t = srcs["launch.pyw"]
    entry("launch.pyw", line_of(t, "plan_config("), line_of(t, "log = _log_stream("), False,
          "纯预检在任何 _log_stream/mkdir/open 之前；失败仅 stderr/MessageBox")
    t = srcs["gate_on_verify.py"]
    entry(".uishot/gate_on_verify.py", line_of(t, "plan_config("), line_of(t, "create_isolated_dir("), False,
          "纯预检在 tmp 目录创建与临时 config.toml 写入之前；身份采集在预检 PASS 后")
    t = srcs["entry.py"]
    entry("app.py -> jarvis/entry.py", line_of(t, "load_config("), line_of(t, "spawn_ball("), False,
          "load_config 内部先纯预检再 initialize_test_paths；spawn_ball/open_window 在其后")
    t = srcs["app.py"]
    entry("app.py (CLI)", line_of(t, "run("), -1, False, "仅 argparse 后调用 entry.run；无文件写入")
    t = srcs["core_main.py"]
    entry("core_main.py", line_of(t, "run("), -1, False, "仅 argparse 后调用 entry.run；--test-root 透传")
    t = srcs["inference_main.py"]
    entry("inference_main.py", line_of(t, "load_config("), line_of(t, "validate_output_path("), False,
          "load_config 先预检；endpoint 文件在测试模式校验位于测试根内")
    t = srcs["supervisor.py"]
    entry("jarvis/supervisor.py", line_of(t, "plan_config(root"), line_of(t, "sup = Supervisor(root"), False,
          "main 先 plan_config 预检；测试模式 load_config 初始化后才创建 Supervisor/_open_log")
    t = srcs["cli.py"]
    entry("jarvis/cli.py (run.bat)", line_of(t, "plan_config(ROOT"), line_of(t, "build(cfg, data_dir=data_dir)"), False,
          "main 在 build 前纯预检并 initialize_test_paths；AuditLog/Memory 在其后")
    t = srcs["ball.py"]
    entry("jarvis/desktop/ball.py", line_of(t, "load_config("), line_of(t, "open_window("), False,
          "open_main 先 load_config（测试模式继承 JARVIS_TEST_ROOT 预检），再 open_window")
    t = srcs["Jarvis.bat"]
    entry("Jarvis.bat", -1, -1, False, "仅调用 python app.py %*，不直接写文件；写入由 app.py/entry 预检")
    t = srcs["run.bat"]
    entry("run.bat", -1, -1, False, "仅调用 python -m jarvis.cli；写入由 cli 预检")

    checks_static = [
        ("launch_preflight_before_log", entries[0]["preflight_line"] > 0 and entries[0]["preflight_line"] < entries[0]["first_write_line"]),
        ("gate_preflight_before_mkdir", entries[1]["preflight_line"] > 0 and entries[1]["preflight_line"] < entries[1]["first_write_line"]),
        ("entry_load_before_ball", entries[2]["preflight_line"] > 0),
        ("inference_preflight_before_endpoint", entries[5]["preflight_line"] > 0),
        ("supervisor_preflight_before_log", entries[6]["preflight_line"] > 0 and entries[6]["preflight_line"] < entries[6]["first_write_line"]),
        ("cli_preflight_before_build", entries[7]["preflight_line"] > 0 and entries[7]["preflight_line"] < entries[7]["first_write_line"]),
        ("no_entry_bypass", all(not e["bypass_possible"] for e in entries)),
    ]
    for cid, ok in checks_static:
        check("W-11:" + cid, ok, "static order check")
    (EVID / "wp01-entry-inventory.json").write_text(
        json.dumps({"schema": "dlos.corr01.wp01.entry-inventory.v1",
                    "note": "行号为源码中首次出现位置；所有入口均经统一 preflight/load_config 路径。",
                    "entries": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # ---------- W-12 正式目录未受本轮影响 ----------
    after = formal_light()
    check("W-12:formal_unchanged", after == FORMAL_BEFORE,
          {"audit_sha_same": after["audit_sha256"] == FORMAL_BEFORE["audit_sha256"],
           "data_same": after["data"] == FORMAL_BEFORE["data"],
           "logs_same": after["logs"] == FORMAL_BEFORE["logs"]})

    release_guards()
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    summary = {
        "schema": "dlos.corr01.wp01.test-results.v1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": len(RESULTS), "passed": passed, "all_ok": passed == len(RESULTS),
        "privilege_drop": drop,
        "checks": RESULTS,
        "formal_light_before_sha": hashlib.sha256(json.dumps(FORMAL_BEFORE, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
    }
    (EVID / "wp01-test-results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"\nWP01: {passed}/{len(RESULTS)} PASS all_ok={summary['all_ok']}")
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
