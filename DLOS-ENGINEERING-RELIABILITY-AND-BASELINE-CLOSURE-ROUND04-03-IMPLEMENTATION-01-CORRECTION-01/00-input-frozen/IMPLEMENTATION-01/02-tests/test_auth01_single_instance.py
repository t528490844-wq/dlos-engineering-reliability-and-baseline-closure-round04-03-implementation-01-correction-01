"""AUTH-01 单实例检测验证：三轮重复启动、正常退出、异常恢复、标题无关、外来端口拒绝。"""
import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
REMED = BASE / "01-remediation"
TEST_ROOT = BASE / "02-tests/test-root-auth01"
PORT = 8765
PY = sys.executable


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hash_tree(root: Path) -> dict:
    out = {}
    for dp, _ds, fs in os.walk(root):
        for n in sorted(fs):
            p = Path(dp) / n
            try:
                out[p.relative_to(root).as_posix()] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
            except OSError as e:
                out[p.relative_to(root).as_posix()] = {"error": str(e)}
    return out


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def get_status(port: int):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/auth/status", timeout=2) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}


def shutdown(port: int) -> bool:
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def launch_once(extra_env=None, timeout=45):
    env = dict(os.environ)
    env.update({"JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1",
                "JARVIS_TEST_ROOT": str(TEST_ROOT)})
    if extra_env:
        env.update(extra_env)
    log = TEST_ROOT / "logs/launch-run.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8", newline="\n") as lf:
        lf.write(f"\n=== launch at {datetime.now(timezone.utc).isoformat()} ===\n")
        lf.flush()
        p = subprocess.Popen([PY, "-X", "utf8", str(REMED / "launch.pyw")],
                             cwd=str(REMED), env=env, stdout=lf, stderr=subprocess.STDOUT)
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return p, None, "TIMEOUT"
        return p, rc, None


def wait_service(port: int, want_up: bool, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if port_open(port) == want_up:
            return True
        time.sleep(0.25)
    return False


def main():
    PROD = Path(r"E:\Jarvis")
    formal_before = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    audit_sha_before = sha256(PROD / "data/audit.jsonl")
    results = []

    def add(cid, ok, detail):
        results.append({"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})

    # S-00 端口初始状态
    add("S-00", not port_open(PORT), {"port": PORT, "initially_open": port_open(PORT)})

    # S-01 首次启动
    p1, rc1, err = launch_once()
    up1 = wait_service(PORT, True, 30)
    code, st1 = get_status(PORT)
    add("S-01", up1 and code == 200 and st1.get("require_auth") in (True, False)
        and "active_sessions" in st1, {"returncode": rc1, "err": err, "status_code": code,
                                       "identity_keys": sorted(st1)[:12]})

    # S-02～S-04 三轮重复启动（必须识别已有实例，且不产生第二个服务）
    repeats = []
    for i in (1, 2, 3):
        pr, rcr, errr = launch_once(timeout=15)
        repeats.append({"round": i, "returncode": rcr, "err": errr, "port_open": port_open(PORT)})
    code_r, st_r = get_status(PORT)
    add("S-02", all(x["returncode"] == 0 and x["err"] is None for x in repeats)
        and port_open(PORT) and code_r == 200,
        {"repeats": repeats, "status_after": code_r})

    # S-05 窗口标题变化不影响单实例检测（单元探针 + 真实身份端点）
    code_probe = (
        "import sys,json; sys.path.insert(0, r'" + str(REMED) + "');"
        "import launch; print(json.dumps(launch._probe(" + str(PORT) + ")))"
    )
    pr = subprocess.run([PY, "-X", "utf8", "-c", code_probe], cwd=str(REMED),
                        capture_output=True, text=True, encoding="utf-8")
    probe = json.loads(pr.stdout.strip().splitlines()[-1])
    add("S-05", probe.get("status") == "jarvis", {"probe": probe})

    # S-06 正常退出
    sd = shutdown(PORT)
    down = wait_service(PORT, False, 20)
    add("S-06", sd and down, {"shutdown_http": sd, "port_closed": down})

    # S-07 关闭后可重新启动
    p2, rc2, err2 = launch_once()
    up2 = wait_service(PORT, True, 30)
    add("S-07", up2, {"returncode": rc2, "err": err2})

    # S-08 异常退出（强制终止上一步launch.pyw服务进程）后恢复
    p2.kill()
    p2.wait(timeout=5)
    killed = [p2.pid]
    down_kill = wait_service(PORT, False, 20)
    p3, rc3, err3 = launch_once()
    up3 = wait_service(PORT, True, 30)
    add("S-08", down_kill and up3, {"killed_pids": killed, "down_after_kill": down_kill,
                                    "recovered": up3, "returncode": rc3, "err": err3})
    p3.kill()
    p3.wait(timeout=5)
    wait_service(PORT, False, 20)

    # 先关闭 Jarvis 再测外来服务
    shutdown(PORT)
    wait_service(PORT, False, 20)

    # S-09 外来服务占用 8765 → 拒绝盲目启动第二个实例
    class Foreign(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = b'{"hello":"foreign-service"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Foreign)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    time.sleep(0.3)
    pf, rcf, errf = launch_once(timeout=15)
    probe_foreign = subprocess.run(
        [PY, "-X", "utf8", "-c", "import sys,json; sys.path.insert(0, r'" + str(REMED)
         + "'); import launch; print(json.dumps(launch._probe(8765)))"],
        cwd=str(REMED), capture_output=True, text=True, encoding="utf-8")
    srv.shutdown()
    srv.server_close()
    add("S-09", rcf == 2 and "foreign" in probe_foreign.stdout,
        {"returncode": rcf, "err": errf, "probe": probe_foreign.stdout.strip()})

    # 标题无关性专项：静态服务只改 <title>，身份端点合法 → 判为 jarvis
    class TitleVariant(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/auth/status"):
                body = json.dumps({"require_auth": True, "active_sessions": 0,
                                   "session_ttl": 1800, "policies": [],
                                   "thresholds": {"face": 0.82, "voice": 0.8},
                                   "unlocked": False}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
            else:
                body = "<html><head><title>完全不同的页面标题</title></head></html>".encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv2 = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), TitleVariant)
    th2 = threading.Thread(target=srv2.serve_forever, daemon=True)
    th2.start()
    time.sleep(0.3)
    probe_title = subprocess.run(
        [PY, "-X", "utf8", "-c", "import sys,json; sys.path.insert(0, r'" + str(REMED)
         + "'); import launch; print(json.dumps(launch._probe(8765)))"],
        cwd=str(REMED), capture_output=True, text=True, encoding="utf-8")
    srv2.shutdown()
    srv2.server_close()
    add("S-10", "jarvis" in probe_title.stdout, {"probe": probe_title.stdout.strip()})

    formal_after = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    drifts = {d: {"added": sorted(set(formal_after[d]) - set(formal_before[d])),
                  "removed": sorted(set(formal_before[d]) - set(formal_after[d])),
                  "changed": [k for k in set(formal_before[d]) & set(formal_after[d])
                              if formal_before[d][k] != formal_after[d][k]]} for d in formal_before}
    audit_unchanged = sha256(PROD / "data/audit.jsonl") == audit_sha_before
    add("S-11", all(not any(v.values()) for v in drifts.values()) and audit_unchanged,
        {"drifts": drifts, "audit_unchanged": audit_unchanged})

    out = {
        "schema": "dlos.round04-03.impl01.auth01-results.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "port": PORT,
        "tests_total": len(results),
        "tests_passed": sum(1 for x in results if x["status"] == "PASS"),
        "all_ok": all(x["status"] == "PASS" for x in results),
        "formal_directory_drift": drifts,
        "checks": results,
    }
    (BASE / "evidence/auth01-test-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"total": len(results), "passed": out["tests_passed"],
                      "failed": [x["id"] for x in results if x["status"] != "PASS"],
                      "formal_drift": drifts, "audit_unchanged": audit_unchanged},
                     ensure_ascii=False, indent=2))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
