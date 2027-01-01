# -*- coding: utf-8 -*-
"""WP04 · AUTH-01 单实例保持性 + 限定综合回归（5 项）。

不扩大为完整产品回归、不跑长稳、不启用 L4/ComfyUI/自学习；不修改端口/WS 契约/权限模型/HTML 标题。
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
REMED = WS / "01-remediation"
EVID = WS / "05-evidence"
LOGS = WS / "06-logs"
FORMAL = Path(r"E:\Jarvis")
PY = sys.executable
PORT = 8765
IDENTITY_KEYS = ("require_auth", "active_sessions", "session_ttl", "policies", "thresholds", "unlocked")

sys.path.insert(0, str(REMED))
sys.path.insert(0, str(EVID))
from jarvis.isolation import remove_isolated_tree  # noqa: E402
import wp02_acl  # noqa: E402  (not used for writes; just module import check)


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def formal_light() -> dict:
    audit = FORMAL / "data" / "audit.jsonl"
    data_files = {}
    for dirpath, _dn, fns in os.walk(FORMAL / "data"):
        for fn in fns:
            q = Path(dirpath) / fn
            data_files[q.relative_to(FORMAL).as_posix()] = {
                "bytes": q.stat().st_size, "sha256": sha256_file(q)}
    other = {}
    for sub in ("models", "runtime"):
        for dirpath, _dn, fns in os.walk(FORMAL / sub):
            for fn in fns:
                q = Path(dirpath) / fn
                st = os.stat(q)
                other[q.relative_to(FORMAL).as_posix()] = {
                    "bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "nlink": st.st_nlink}
    return {
        "audit_sha256": sha256_file(audit) if audit.exists() else "",
        "audit_record_count": len(audit.read_text(encoding="utf-8").splitlines()) if audit.exists() else 0,
        "data_files": data_files, "models_runtime": other,
        "logs_dir_exists": (FORMAL / "logs").exists(),
    }


def clean_root(p: Path) -> None:
    if p.exists():
        try:
            remove_isolated_tree(p, test_root="E:\\", required_prefix="DLOS-CORR01-WP04-")
        except Exception:
            pass
    for _ in range(10):
        if not p.exists():
            break
        time.sleep(0.2)


def port_open(port: int = PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def http_get(path: str = "/api/auth/status", timeout: float = 1.5):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout) as r:
        return r.status, r.read(65536).decode("utf-8", "replace")


def is_jarvis(obj) -> bool:
    return (isinstance(obj, dict) and all(k in obj for k in IDENTITY_KEYS)
            and isinstance(obj.get("require_auth"), bool)
            and isinstance(obj.get("unlocked"), bool)
            and isinstance(obj.get("active_sessions"), int))


def wait_jarvis(timeout: float = 30.0) -> tuple[bool, float]:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            code, body = http_get(timeout=1.0)
            if code == 200 and is_jarvis(json.loads(body)):
                return True, round(time.time() - t0, 2)
        except Exception:
            pass
        time.sleep(0.3)
    return False, round(time.time() - t0, 2)


def wait_closed(timeout: float = 15.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not port_open():
            return True
        time.sleep(0.25)
    return not port_open()


def launch_env(root: Path) -> dict:
    env = dict(os.environ)
    env.update({"JARVIS_TEST_ROOT": str(root), "JARVIS_HEADLESS": "1",
                "JARVIS_DEPS": r"E:\0\pydeps", "PYTHONIOENCODING": "utf-8"})
    return env


def run_launch(root: Path, timeout: int = 25) -> tuple[int, float, str]:
    t0 = time.time()
    r = subprocess.run([PY, "-X", "utf8", "launch.pyw"], cwd=str(REMED), env=launch_env(root),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    return r.returncode, round(time.time() - t0, 2), (r.stdout or "") + (r.stderr or "")


def start_launch(root: Path) -> subprocess.Popen:
    return subprocess.Popen([PY, "-X", "utf8", "launch.pyw"], cwd=str(REMED), env=launch_env(root),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read_log(root: Path) -> str:
    p = root / "logs" / "app.log"
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def shutdown_http() -> int:
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/shutdown", data=b"{}", method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status
    except Exception:
        return -1


def stop_proc(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass


def start_dummy(kind: str) -> subprocess.Popen:
    if kind == "foreign_json":
        code = (
            "import http.server,json\n"
            "class H(http.server.BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        b=json.dumps({'hello':'world'}).encode()\n"
            "        self.send_response(200);self.send_header('Content-Type','application/json')\n"
            "        self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)\n"
            "    def log_message(self,*a): pass\n"
            "http.server.HTTPServer(('127.0.0.1',8765),H).serve_forever()\n")
    elif kind == "http500":
        code = (
            "import http.server\n"
            "class H(http.server.BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        b=b'{}'\n"
            "        self.send_response(500);self.send_header('Content-Length',str(len(b)))\n"
            "        self.end_headers();self.wfile.write(b)\n"
            "    def log_message(self,*a): pass\n"
            "http.server.HTTPServer(('127.0.0.1',8765),H).serve_forever()\n")
    else:  # tcp_not_ready
        code = (
            "import socket,time,threading\n"
            "s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)\n"
            "s.bind(('127.0.0.1',8765));s.listen(8)\n"
            "def hold(c):\n"
            "    time.sleep(30)\n"
            "    try: c.close()\n"
            "    except Exception: pass\n"
            "while True:\n"
            "    c,_=s.accept();threading.Thread(target=hold,args=(c,),daemon=True).start()\n")
    proc = subprocess.Popen([PY, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        if port_open():
            break
        time.sleep(0.1)
    return proc


def main() -> int:
    before = formal_light()
    ev: dict = {
        "schema": "dlos.corr01.wp04.auth01-retention-and-regression.v1",
        "captured_utc": utcnow(),
        "auth01": {"scenarios": []},
        "combined_regression": {"items": []},
        "formal_before": before,
        "all_ok": False,
    }
    lines: list[str] = []
    ok_all = True

    def log(s: str) -> None:
        lines.append(s)
        print(s)

    def rec(section: str, sid: str, passed: bool, detail: dict) -> None:
        nonlocal ok_all
        ok_all = ok_all and passed
        ev[section]["scenarios" if section == "auth01" else "items"].append(
            {"id": sid, "passed": passed, "detail": detail})
        log(f"  [{'ok' if passed else 'FAIL'}] {sid}  {json.dumps(detail, ensure_ascii=False)[:220]}")

    root_a = Path(r"E:\DLOS-CORR01-WP04-AUTH01")
    clean_root(root_a)

    # ---------- A1 首次启动 ----------
    p1 = start_launch(root_a)
    up1, t_up1 = wait_jarvis(30)
    code1, body1 = (-1, "")
    if up1:
        code1, body1 = http_get()
    logtxt = read_log(root_a)
    rec("auth01", "A1-01_first_launch", up1 and p1.poll() is None, {
        "pid": p1.pid, "up": up1, "ready_s": t_up1, "http_code": code1,
        "identity_keys_present": is_jarvis(json.loads(body1)) if body1 else False,
        "log_has_preflight": "隔离预检" in logtxt, "log_has_unreachable": "实例探测：unreachable" in logtxt,
        "launch_port": 8765,
    })

    # ---------- A1 二次 / 多次启动（单实例） ----------
    rc2, t2, out2 = run_launch(root_a)
    still1 = p1.poll() is None and port_open()
    logtxt = read_log(root_a)
    rec("auth01", "A1-02_second_launch_single_instance",
        rc2 == 0 and still1 and "已在运行，唤起窗口" in logtxt, {
            "rc": rc2, "elapsed_s": t2, "first_still_running": still1,
            "log_has_already_running": "已在运行，唤起窗口" in logtxt,
            "stdout_tail": out2.splitlines()[-2:],
        })
    rc3, t3, _ = run_launch(root_a)
    still1b = p1.poll() is None and port_open()
    rec("auth01", "A1-03_multiple_launch_single_instance", rc3 == 0 and still1b, {
        "rc": rc3, "elapsed_s": t3, "first_still_running": still1b,
    })

    # ---------- A1 正常退出 ----------
    sc = shutdown_http()
    try:
        rc_exit = p1.wait(timeout=20)
    except subprocess.TimeoutExpired:
        rc_exit = None
        stop_proc(p1)
    closed = wait_closed(10)
    rec("auth01", "A1-04_normal_exit", sc == 200 and closed, {
        "shutdown_http": sc, "process_exit_code": rc_exit, "port_closed": closed,
    })

    # ---------- A1 异常退出后恢复 ----------
    p2 = start_launch(root_a)
    up2, t_up2 = wait_jarvis(30)
    p2.kill()
    p2.wait(timeout=10)
    closed2 = wait_closed(10)
    p3 = start_launch(root_a)
    up3, t_up3 = wait_jarvis(30)
    rec("auth01", "A1-05_abnormal_exit_and_recovery", up2 and closed2 and up3, {
        "first_up": up2, "ready_s": t_up2, "after_kill_port_closed": closed2,
        "recovered_up": up3, "recovery_ready_s": t_up3,
    })
    shutdown_http()
    try:
        p3.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(p3)
    wait_closed(10)

    # ---------- A1 foreign 服务 / 未就绪 / 身份端点异常 ----------
    for kind, sid, expect_text in [
        ("foreign_json", "A1-06_foreign_service_json", "非 Jarvis"),
        ("http500", "A1-07_identity_endpoint_http500", "非 Jarvis"),
        ("tcp_not_ready", "A1-08_service_not_ready_timeout", "非 Jarvis"),
    ]:
        dummy = start_dummy(kind)
        try:
            rc, el, _ = run_launch(root_a, timeout=20)
            logtxt = read_log(root_a)
            rec("auth01", sid, rc == 2 and expect_text in logtxt, {
                "dummy": kind, "rc": rc, "elapsed_s": el,
                "log_has_reject": expect_text in logtxt,
                "log_tail": logtxt.splitlines()[-3:],
            })
        finally:
            stop_proc(dummy)
            wait_closed(5)

    # ---------- A1 foreign 后恢复 ----------
    p4 = start_launch(root_a)
    up4, t_up4 = wait_jarvis(30)
    rec("auth01", "A1-09_recovery_after_foreign", up4, {"up": up4, "ready_s": t_up4})
    shutdown_http()
    try:
        p4.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(p4)
    wait_closed(10)

    # ================= 限定综合回归（5 项） =================
    root_b = Path(r"E:\DLOS-CORR01-WP04-REG")
    clean_root(root_b)
    formal_mid = formal_light()

    # R1 AUTH-07 启动前隔离
    rc_formal, _, out_formal = run_launch(Path(r"E:\Jarvis"))
    pb = start_launch(root_b)
    upb, t_upb = wait_jarvis(30)
    rec("combined_regression", "R1_AUTH07_startup_preflight",
        rc_formal == 4 and upb, {
            "formal_root_rc": rc_formal, "formal_reject_tail": out_formal.splitlines()[-2:],
            "valid_root_up": upb, "ready_s": t_upb,
        })

    # R2 AUTH-07 文件系统写保护（运行中）
    sys.path.insert(0, str(REMED))
    from jarvis.isolation import disable_elevated_file_privileges
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    drop = disable_elevated_file_privileges()
    model = FORMAL / "models" / "Qwen3-8B-Q4_K_M.gguf"
    h = k32.CreateFileW(str(model), 0x40000000, 7, None, 3, 0x80, None)
    winerr = 0 if h not in (None, wintypes.HANDLE(-1).value) else ctypes.get_last_error()
    if h not in (None, wintypes.HANDLE(-1).value):
        k32.CloseHandle(h)
    test_write = root_b / "data" / "reg-write-probe.txt"
    test_write.write_text("test-root-writable\n", encoding="utf-8")
    rec("combined_regression", "R2_AUTH07_write_protection",
        winerr == 5 and test_write.exists(), {
            "formal_model_write_open_winerror": winerr, "privilege_drop": drop,
            "test_root_write_ok": test_write.exists(),
        })

    # R3 AUTH-01 单实例（运行中二次启动）
    rc_reg2, t_reg2, _ = run_launch(root_b)
    rec("combined_regression", "R3_AUTH01_single_instance",
        rc_reg2 == 0 and pb.poll() is None and port_open(), {
            "second_launch_rc": rc_reg2, "elapsed_s": t_reg2,
            "first_still_running": pb.poll() is None,
        })

    # R4 AUTH-02 身份头（门禁证据 + 运行中服务身份）
    ident = json.loads((EVID / "wp04-gate-identity.json").read_text(encoding="utf-8"))
    code_live, body_live = http_get()
    live_ok = code_live == 200 and is_jarvis(json.loads(body_live))
    ident_ok = (ident.get("schema") == "dlos.gate.engineering-identity.v1"
                and ident.get("git_head") == "e0171d8d45b189ed1034cab2a69570ecee786b44"
                and ident.get("branch") == "master"
                and ident.get("end_snapshot_match") is True
                and bool(ident.get("start_time_utc")) and bool(ident.get("end_time_utc"))
                and isinstance(ident.get("test_code_snapshot"), dict)
                and isinstance(ident.get("test_config_identity"), dict)
                and ident["test_config_identity"].get("require_auth") is True
                and ident.get("unavailable_fields") == [])
    rec("combined_regression", "R4_AUTH02_identity_header", ident_ok and live_ok, {
        "gate_identity_ok": ident_ok, "end_snapshot_match": ident.get("end_snapshot_match"),
        "start_time_utc": ident.get("start_time_utc"), "end_time_utc": ident.get("end_time_utc"),
        "test_code_snapshot": ident.get("test_code_snapshot"),
        "live_identity_ok": live_ok,
    })

    # R5 四者交互（运行中：写保护 + 单实例 + 门禁拒绝正式根 + 正式目录不变）
    rc_gate_formal, _, out_gate = run_launch(Path(r"E:\Jarvis"))  # launch 拒绝正式根
    rc_gate_script, el_gate, out_gate_script = (None, None, "")
    r = subprocess.run([PY, "-X", "utf8", ".uishot/gate_on_verify.py"], cwd=str(REMED),
                       env={**os.environ, "JARVIS_TEST_ROOT": r"E:\Jarvis", "JARVIS_DEPS": r"E:\0\pydeps"},
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    rc_gate_script = r.returncode
    still_b = pb.poll() is None and port_open()
    shutdown_http()
    try:
        pb.wait(timeout=20)
    except subprocess.TimeoutExpired:
        stop_proc(pb)
    wait_closed(10)
    formal_after = formal_light()
    formal_ok = formal_after == before
    rec("combined_regression", "R5_interaction_four_way",
        rc_formal == 4 and rc_gate_script == 2 and winerr == 5 and rc_reg2 == 0 and still_b and formal_ok, {
            "launch_formal_reject_rc": rc_formal,
            "gate_formal_reject_rc": rc_gate_script,
            "formal_write_open_winerror": winerr,
            "second_launch_rc": rc_reg2,
            "server_still_running_before_shutdown": still_b,
            "formal_unchanged": formal_ok,
        })

    # 静态契约检查：未改端口/WS/权限模型/HTML 标题
    r = subprocess.run(["git", "diff", "--name-only"], cwd=str(REMED), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    changed = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    forbidden_prefixes = ("jarvis/server/", "jarvis/security/", "jarvis/ui/", "jarvis/net.py",
                          "jarvis/contracts.py")
    contract_ok = (not any(c.startswith(forbidden_prefixes) for c in changed)
                   and "jarvis/isolation.py" not in changed)  # isolation 为新增 untracked 文件
    launch_txt = (REMED / "launch.pyw").read_text(encoding="utf-8")
    rec("combined_regression", "R6_contract_unchanged_static",
        contract_ok and "PORT = 8765" in launch_txt and "_JARVIS_IDENTITY_KEYS" in launch_txt, {
            "git_diff_name_only": changed,
            "forbidden_touched": [c for c in changed if c.startswith(forbidden_prefixes)],
            "port_8765": "PORT = 8765" in launch_txt,
            "no_html_title_detection": "title" not in launch_txt.lower(),
        })

    # 清理测试根
    clean_root(root_a)
    clean_root(root_b)

    ev["formal_after"] = formal_light()
    ev["formal_unchanged"] = ev["formal_after"] == before
    ok_all = ok_all and ev["formal_unchanged"]
    ev["all_ok"] = ok_all
    ev["summary"] = {
        "auth01": f"{sum(1 for x in ev['auth01']['scenarios'] if x['passed'])}/{len(ev['auth01']['scenarios'])}",
        "regression": f"{sum(1 for x in ev['combined_regression']['items'] if x['passed'])}/{len(ev['combined_regression']['items'])}",
    }
    (EVID / "wp04-auth01-regression.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    log(f"WP04 AUTH-01: {ev['summary']['auth01']}, regression: {ev['summary']['regression']}, "
        f"formal_unchanged={ev['formal_unchanged']}, all_ok={ok_all}")
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "wp04-auth01-regression.out").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
