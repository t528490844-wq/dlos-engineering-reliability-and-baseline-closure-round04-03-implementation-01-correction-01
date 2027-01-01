"""有限综合回归：仅覆盖 AUTH-07 隔离 / AUTH-01 单实例 / AUTH-02 身份头 / 三者交互 / 门禁接口兼容性。

不扩大为完整产品回归，不执行 8 小时稳定性或三个独立长稳周期。
"""
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
REMED = BASE / "01-remediation"
PROD = Path(r"E:\Jarvis")
GATE_ROOT = Path(r"E:\DLOS-IMPL01-GATE-TEST")
INT_ROOT = BASE / "02-tests/integrated-test-root"
PORT = 8765
PY = sys.executable
BASELINE = json.loads((BASE / "00-baseline/formal-directories-before.json").read_text(encoding="utf-8"))
ORIG_GATE = BASE / "00-baseline/originals/.uishot/gate_on_verify.py"

results = []


def add(cid, ok, detail):
    results.append({"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"[{'ok' if ok else 'FAIL'}] {cid} {json.dumps(detail, ensure_ascii=False)[:300]}")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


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


def formal_state():
    return {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}


def compare_to_baseline(state):
    drifts = {}
    for d in ("data", "browser-profile", "runtime"):
        base_files = {k: {"bytes": v["bytes"], "sha256": v["sha256"]} for k, v in BASELINE[d]["files"].items()}
        cur = state[d]
        drifts[d] = {
            "added": sorted(set(cur) - set(base_files)),
            "removed": sorted(set(base_files) - set(cur)),
            "changed": sorted(k for k in set(cur) & set(base_files) if cur[k] != base_files[k]),
        }
    return drifts


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def wait_port(port: int, want: bool, timeout=60) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if port_open(port) == want:
            return True
        time.sleep(0.25)
    return False


def get_status():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/auth/status", timeout=2) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}


def shutdown():
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/shutdown", data=b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def listener_pids(port: int):
    r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    pids = set()
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0].upper() == "TCP" and parts[1].endswith(f":{port}") \
                and parts[3].upper() == "LISTENING":
            pids.add(parts[4])
    return sorted(pids)


def launch(extra_env=None, wait=25):
    env = dict(os.environ)
    env.update({"JARVIS_HEADLESS": "1", "JARVIS_NO_BALL": "1", "JARVIS_TEST_ROOT": str(INT_ROOT)})
    if extra_env:
        env.update(extra_env)
    log = INT_ROOT / "logs/launch-run.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    lf = log.open("a", encoding="utf-8", newline="\n")
    lf.write(f"\n=== integrated launch at {datetime.now(timezone.utc).isoformat()} ===\n")
    lf.flush()
    p = subprocess.Popen([PY, "-X", "utf8", str(REMED / "launch.pyw")],
                         cwd=str(REMED), env=env, stdout=lf, stderr=subprocess.STDOUT)
    try:
        rc = p.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        return p, None, lf
    lf.close()
    return p, rc, lf


def main():
    before = formal_state()
    audit_sha_before = sha256(PROD / "data/audit.jsonl")
    formal_before = before

    # R-01 正式目录与基线冻结一致
    drifts0 = compare_to_baseline(before)
    add("R-01", all(not any(v.values()) for v in drifts0.values()),
        {"drifts_vs_freeze": drifts0,
         "counts": {d: len(before[d]) for d in before}})

    # 准备干净的综合测试根
    if INT_ROOT.exists():
        shutil.rmtree(INT_ROOT)
    INT_ROOT.mkdir(parents=True)
    if port_open(PORT):
        add("R-02", False, {"error": f"port {PORT} already open before integrated test"})
        return finish(before, audit_sha_before, formal_before)

    # R-02 启动器 + AUTH-07 隔离交互：首启，服务只在测试根内写入
    p1, rc1, lf1 = launch(wait=20)
    up = wait_port(PORT, True, 60)
    code, st = get_status() if up else (0, {})
    pids = listener_pids(PORT) if up else []
    log_text = (INT_ROOT / "logs/app.log").read_text(encoding="utf-8", errors="replace") \
        if (INT_ROOT / "logs/app.log").is_file() else ""
    test_files = sorted(str(p.relative_to(INT_ROOT).as_posix()) for p in INT_ROOT.rglob("*") if p.is_file())
    formal_after_start = formal_state()
    drifts_start = compare_to_baseline(formal_after_start)
    add("R-02", up and code == 200 and pids and len(pids) == 1
        and (INT_ROOT / "data/audit.jsonl").is_file()
        and (INT_ROOT / "browser-profile").is_dir()
        and "隔离模式" in log_text and str(INT_ROOT) in log_text
        and all(not any(v.values()) for v in drifts_start.values()),
        {"first_launch_wait": rc1, "port_open": up, "status_code": code,
         "listener_pids": pids, "isolation_log": "隔离模式" in log_text,
         "test_root_audit": (INT_ROOT / "data/audit.jsonl").is_file(),
         "test_root_browser_profile": (INT_ROOT / "browser-profile").is_dir(),
         "test_root_written_files": test_files[:20],
         "formal_drift_during_start": drifts_start})

    # R-03 重复启动三轮：均返回 0，监听 PID 仍唯一且不变
    repeats = []
    for i in range(3):
        pr, rc, lf = launch(wait=20)
        if lf:
            lf.close()
        repeats.append({"round": i + 1, "returncode": rc, "port_open": port_open(PORT),
                        "listener_pids": listener_pids(PORT)})
    pids_after = listener_pids(PORT)
    add("R-03", all(r["returncode"] == 0 and r["port_open"] for r in repeats)
        and len(pids_after) == 1 and pids_after == pids,
        {"repeats": repeats, "pids_after": pids_after, "single_pid_unchanged": pids_after == pids})

    # R-04 正常关闭 → 重新启动 → 再关闭（交互恢复路径）
    sd1 = shutdown()
    down1 = wait_port(PORT, False, 30)
    if p1.poll() is None:
        try:
            p1.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p1.terminate()
    p2, rc2, lf2 = launch(wait=20)
    up2 = wait_port(PORT, True, 60)
    code2, _ = get_status() if up2 else (0, {})
    pids2 = listener_pids(PORT) if up2 else []
    sd2 = shutdown() if up2 else False
    down2 = wait_port(PORT, False, 30)
    if p2.poll() is None:
        try:
            p2.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p2.terminate()
    if lf2:
        lf2.close()
    add("R-04", sd1 and down1 and up2 and code2 == 200 and len(pids2) == 1 and sd2 and down2,
        {"shutdown1": sd1, "down1": down1, "relaunch_up": up2, "status2": code2,
         "pids2": pids2, "shutdown2": sd2, "down2": down2})

    # R-05 AUTH-02 身份头在测试根隔离下的真实门禁（与 AUTH-07 交互）
    for sub in ("data", "logs", "browser-profile", "cache", "outputs"):
        q = GATE_ROOT / sub
        if q.exists():
            shutil.rmtree(q, ignore_errors=True)
    ident_out = BASE / "evidence/gate-identity-integrated.json"
    log_p = BASE / "02-tests/integrated-gate-run.log"
    env = dict(os.environ)
    env["JARVIS_TEST_ROOT"] = str(GATE_ROOT)
    env["JARVIS_GATE_IDENTITY_OUT"] = str(ident_out)
    env.setdefault("JARVIS_DEPS", r"E:\0\pydeps")
    with log_p.open("w", encoding="utf-8", newline="\n") as lf:
        pr = subprocess.run([PY, "-X", "utf8", str(REMED / ".uishot/gate_on_verify.py")],
                            cwd=str(REMED), env=env, stdout=lf, stderr=subprocess.STDOUT, timeout=600)
    glog = log_p.read_text(encoding="utf-8", errors="replace")
    ident = json.loads(ident_out.read_text(encoding="utf-8")) if ident_out.is_file() else {}
    iso_cfg = ident.get("test_config_identity", {}).get("isolated_config_path", "")
    cfg_sha = sha256(REMED / "config.toml")
    gate_ok = (pr.returncode == 0 and "通过 14 / 14" in glog
               and ident.get("git_head") == "e0171d8d45b189ed1034cab2a69570ecee786b44"
               and ident.get("branch") == "master"
               and ident.get("workspace_clean") is False
               and ident.get("tracked_diff_status") == "dirty(4 lines)"
               and ident.get("untracked_file_count") == 1
               and ident.get("untracked_sample") == ["jarvis/isolation.py"]
               and ident.get("version_string") == "0.35.8"
               and ident.get("nearest_tag") == "v0.35.8"
               and ident.get("nearest_tag_commit") == "6be35dc0552ed5daf01a59b7eec2023b00fc3d7f"
               and ident.get("tag_equals_head") is False
               and ident.get("head_commits_ahead_of_tag") == "5"
               and ident.get("test_config_identity", {}).get("require_auth") is True
               and ident.get("test_config_identity", {}).get("template_config_sha256") == cfg_sha
               and ident.get("end_snapshot_match") is True
               and str(iso_cfg).startswith(str(GATE_ROOT / "tmp"))
               and bool(ident.get("test_code_snapshot", {}).get("digest_sha256")))
    formal_after_gate = formal_state()
    drifts_gate = compare_to_baseline(formal_after_gate)
    add("R-05", gate_ok and all(not any(v.values()) for v in drifts_gate.values()),
        {"gate_returncode": pr.returncode, "log": str(log_p), "identity_json": str(ident_out),
         "isolated_config_under_test_root": str(iso_cfg).startswith(str(GATE_ROOT / "tmp")),
         "identity_head": ident.get("git_head"), "tracked_diff_status": ident.get("tracked_diff_status"),
         "untracked_sample": ident.get("untracked_sample"), "end_snapshot_match": ident.get("end_snapshot_match"),
         "formal_drift_after_gate": drifts_gate})

    # R-06 原正式门禁接口兼容性：14 个用例名与基线一致、全部通过、无新增必填参数、开发配置未变
    orig_cases = re.findall(r'@case\("([^"]+)"\)', ORIG_GATE.read_text(encoding="utf-8"))
    new_cases = re.findall(r'@case\("([^"]+)"\)', (REMED / ".uishot/gate_on_verify.py").read_text(encoding="utf-8"))
    ok_lines = [ln for ln in glog.splitlines() if "[ok]" in ln]
    launch_src = (REMED / "launch.pyw").read_text(encoding="utf-8")
    entry_diff = subprocess.run(["git", "diff", "--", "jarvis/entry.py"], cwd=str(REMED),
                                capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    ws_port_touched = any(tok in entry_diff.lower() for tok in ("websocket", "/ws", "8765", "serve("))
    add("R-06", orig_cases == new_cases and len(new_cases) == 14 and len(ok_lines) == 14
        and "通过 14 / 14" in glog and "PORT = 8765" in launch_src
        and "require_auth = false" in (REMED / "config.toml").read_text(encoding="utf-8")
        and not ws_port_touched,
        {"orig_case_count": len(orig_cases), "new_case_count": len(new_cases),
         "case_names_identical": orig_cases == new_cases, "ok_lines": len(ok_lines),
         "port_constant_unchanged": "PORT = 8765" in launch_src,
         "entry_diff_touches_ws_or_port": ws_port_touched,
         "dev_config_require_auth_false": "require_auth = false" in (REMED / "config.toml").read_text(encoding="utf-8")})

    # R-07 修改范围与回滚基线状态一致
    changed = subprocess.run(["git", "diff", "--name-only"], cwd=str(REMED), capture_output=True,
                             text=True, encoding="utf-8").stdout.split()
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=str(REMED), capture_output=True,
                            text=True, encoding="utf-8").stdout.split()
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=str(REMED),
                               capture_output=True, text=True, encoding="utf-8").stdout.split()
    numstat = subprocess.run(["git", "diff", "--numstat"], cwd=str(REMED), capture_output=True,
                             text=True, encoding="utf-8").stdout.splitlines()
    rb = json.loads((BASE / "evidence/rollback-verification.json").read_text(encoding="utf-8"))
    fp_match = all(sha256(REMED / rel) == info["sha256"] for rel, info in rb["before"]["fingerprints"].items())
    add("R-07", sorted(changed) == ["app.py", "jarvis/config.py", "jarvis/entry.py", "launch.pyw"]
        and staged == [] and untracked == ["jarvis/isolation.py"] and fp_match,
        {"changed": sorted(changed), "staged": staged, "untracked": untracked,
         "numstat": numstat, "matches_rollback_before_fingerprints": fp_match})

    # R-08 全部综合回归结束后正式目录仍与冻结基线一致，审计 SHA 不变
    after = formal_state()
    drifts_end = compare_to_baseline(after)
    audit_sha_after = sha256(PROD / "data/audit.jsonl")
    add("R-08", all(not any(v.values()) for v in drifts_end.values())
        and audit_sha_after == audit_sha_before
        and audit_sha_after == "8f196894d07862eeffced9ba7fb669e0759a1bc90710210b0000f4d34e49a970",
        {"drifts_vs_freeze": drifts_end, "audit_sha_before": audit_sha_before,
         "audit_sha_after": audit_sha_after})

    return finish(before, audit_sha_before, formal_before)


def finish(before, audit_sha_before, formal_before):
    out = {
        "schema": "dlos.round04-03.impl01.integrated-regression.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": ["AUTH-07 isolation", "AUTH-01 single instance", "AUTH-02 identity header",
                  "three-way interaction", "original gate interface compatibility"],
        "excluded": ["full product regression", "8-hour stability", "three independent soak cycles"],
        "tests_total": len(results),
        "tests_passed": sum(1 for x in results if x["status"] == "PASS"),
        "all_ok": bool(results) and all(x["status"] == "PASS" for x in results),
        "checks": results,
    }
    (BASE / "evidence/integrated-regression-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"total": out["tests_total"], "passed": out["tests_passed"],
                      "all_ok": out["all_ok"],
                      "failed": [x["id"] for x in results if x["status"] != "PASS"]},
                     ensure_ascii=False, indent=2))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
