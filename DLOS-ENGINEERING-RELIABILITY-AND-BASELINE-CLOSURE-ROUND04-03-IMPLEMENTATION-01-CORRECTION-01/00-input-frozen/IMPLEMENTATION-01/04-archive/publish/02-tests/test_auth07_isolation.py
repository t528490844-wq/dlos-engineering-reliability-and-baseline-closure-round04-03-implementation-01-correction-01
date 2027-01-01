"""AUTH-07 隔离实施验证：路径优先级、越界拒绝、真实启动与正式目录零写入。"""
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

BASE = Path(__file__).resolve().parents[1]
REMED = BASE / "01-remediation"
PROD = Path(r"E:\Jarvis")
TEST_ROOT = BASE / "02-tests/test-root-auth07"
PY = sys.executable


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hash_tree(root: Path) -> dict:
    out = {}
    for dp, _ds, fs in os.walk(root):
        for name in sorted(fs):
            p = Path(dp) / name
            try:
                out[p.relative_to(root).as_posix()] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
            except OSError as e:
                out[p.relative_to(root).as_posix()] = {"error": str(e)}
    return out


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def load_cfg_call(*args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("JARVIS_TEST_ROOT", None)
    if env_extra:
        env.update(env_extra)
    code = (
        "import json,os,sys; sys.path.insert(0, r'" + str(REMED) + "');"
        "from jarvis.config import load; "
        "cfg = load(" + args[0] + ", " + args[1] + "); "
        "print(json.dumps({'paths': {k: str(v) for k,v in cfg.paths.writable_paths().items()},"
        "'mode': os.environ.get('JARVIS_ISOLATION_MODE')}, ensure_ascii=False))"
    )
    return subprocess.run([PY, "-X", "utf8", "-c", code], cwd=str(cwd or REMED),
                          env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")


def main():
    results = []
    formal_before = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    (BASE / "02-tests/auth07-formal-before.json").write_text(
        json.dumps(formal_before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    audit_before = (PROD / "data/audit.jsonl").read_bytes()
    audit_sha_before = hashlib.sha256(audit_before).hexdigest()
    # 历史三条正式启动审计记录（ROUND04-02 期间追加），按内容原型登记保护
    hist_lines = [l for l in audit_before.decode("utf-8").splitlines()
                  if '"request": "启动"' in l and '"action": "features"' in l]
    (BASE / "02-tests/auth07-historical-audit-protection.json").write_text(
        json.dumps({"audit_sha256_before": audit_sha_before,
                    "audit_bytes_before": len(audit_before),
                    "startup_features_line_count": len(hist_lines),
                    "startup_features_lines": hist_lines}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")

    def add(cid, ok, detail):
        results.append({"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})

    # I-01 默认（未激活测试根）→ 生产行为不变
    r = load_cfg_call(f"r'{REMED}'", "")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    add("I-01", r.returncode == 0 and d.get("mode") == "production"
        and d["paths"]["data"] == str(PROD / "data"), d)

    # I-02 显式测试根（--test-root / env）→ 全部可写路径在测试根内
    tr = TEST_ROOT / "explicit-root"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr}'")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    in_root = all(Path(v).resolve().is_relative_to(tr.resolve()) for v in d.get("paths", {}).values()) if d.get("paths") else False
    add("I-02", r.returncode == 0 and d.get("mode") == "test" and in_root
        and d["paths"]["browser_profile"] == str(tr / "browser-profile"), d)

    # I-03 显式测试数据目录（在测试根内）
    dd = tr / "custom-data"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr}', data_dir=r'{dd}'")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    add("I-03", r.returncode == 0 and d.get("paths", {}).get("data") == str(dd), d)

    # I-04 环境变量 JARVIS_TEST_ROOT
    tr_env = TEST_ROOT / "env-root"
    r = load_cfg_call(f"r'{REMED}'", "", env_extra={"JARVIS_TEST_ROOT": str(tr_env)})
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    add("I-04", r.returncode == 0 and d.get("mode") == "test"
        and d["paths"]["root"] == str(tr_env), d)

    # I-05 相对路径 + '..' 规范化到测试根内 → 允许
    rel_target = TEST_ROOT / "rel-base/../rel-root"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{rel_target}'")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    add("I-05", r.returncode == 0 and d.get("mode") == "test"
        and d["paths"]["root"] == str((TEST_ROOT / "rel-root").resolve()), d)

    # I-06 负向：测试根 == 正式根
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{PROD}'")
    add("I-06", r.returncode != 0 and "IsolationError" in r.stderr, {"rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-07 负向：测试根在正式根内
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r\"{PROD / 'data/escape'}\"")
    add("I-07", r.returncode != 0 and "IsolationError" in r.stderr, {"rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-08 负向：显式 data_dir 指向正式 data（即使有测试根）
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr}', data_dir=r\"{PROD / 'data'}\"")
    add("I-08", r.returncode != 0 and "IsolationError" in r.stderr, {"rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-09 负向：含 '..' 的路径规范化后落在正式根
    dot_dot_prod = str(PROD / "data" / "..")
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{dot_dot_prod}'")
    add("I-09", r.returncode != 0 and "IsolationError" in r.stderr,
        {"input": dot_dot_prod, "rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-10 负向：相对路径 data_dir 逃逸
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr}', data_dir=r'../../escape-data'")
    add("I-10", r.returncode != 0 and "IsolationError" in r.stderr, {"rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-11 负向：等价路径表达（大小写 / '.' 段）指向正式 data
    alt = str(PROD).replace("Jarvis", "JARVIS") + "/./data"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr}', data_dir=r'{alt}'")
    add("I-11", r.returncode != 0 and "IsolationError" in r.stderr,
        {"equivalent_path": alt, "rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-12 负向：配置文件 [isolation] test_root 指向正式根
    cfg_dir = TEST_ROOT / "bad-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "config.toml").write_text('[isolation]\ntest_root = "E:/Jarvis"\n', encoding="utf-8")
    r = load_cfg_call(f"r'{cfg_dir}'", "")
    add("I-12", r.returncode != 0 and "IsolationError" in r.stderr, {"rc": r.returncode, "stderr": r.stderr[-400:]})

    # I-13 缺失配置文件 + 显式测试根：不回退正式根
    empty_dir = TEST_ROOT / "no-config"
    empty_dir.mkdir(parents=True, exist_ok=True)
    tr_nc = TEST_ROOT / "no-config-root"
    r = load_cfg_call(f"r'{empty_dir}'", f"test_root=r'{tr_nc}'")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    add("I-13", r.returncode == 0 and d.get("mode") == "test" and d["paths"]["root"] == str(tr_nc)
        and d["paths"]["data"] == str(tr_nc / "data"), d)

    # I-14 测试目录不存在时创建，正式目录零变化
    new_root = TEST_ROOT / "auto-create/nested/test-root"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{new_root}'")
    d = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"err": r.stderr}
    created = (new_root / "data").is_dir() and (new_root / "browser-profile").is_dir() and (new_root / "logs").is_dir()
    add("I-14", r.returncode == 0 and created, {"created": created, "mode": d.get("mode")})

    # I-15 真实启动/退出：独立测试根内写审计、正式目录零新增写入
    live_root = TEST_ROOT / "live-startup"
    port = free_port()
    log_p = BASE / "02-tests/auth07-live-startup.log"
    env = dict(os.environ)
    env.pop("JARVIS_TEST_ROOT", None)
    cmd = [PY, "-X", "utf8", str(REMED / "app.py"), "--port", str(port),
           "--no-browser", "--no-model", "--test-root", str(live_root)]
    with log_p.open("w", encoding="utf-8", newline="\n") as lf:
        proc = subprocess.Popen(cmd, cwd=str(REMED), env=env,
                                stdout=lf, stderr=subprocess.STDOUT)
        reachable = False
        for _ in range(90):
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/auth/status", timeout=1) as resp:
                    reachable = resp.status == 200
                if reachable:
                    break
            except Exception:
                time.sleep(0.25)
        shutdown = False
        if reachable:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"{}",
                                         headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    shutdown = resp.status == 200
            except Exception:
                pass
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
    live_audit = live_root / "data/audit.jsonl"
    live_written = live_audit.is_file() and live_audit.stat().st_size > 0
    add("I-15", reachable and shutdown and proc.returncode == 0 and live_written,
        {"port": port, "reachable": reachable, "shutdown": shutdown,
         "returncode": proc.returncode, "live_audit_bytes": live_audit.stat().st_size if live_audit.is_file() else 0,
         "log": str(log_p)})

    # I-16 环境变量启动路径（app.py 无 --test-root，仅靠 JARVIS_TEST_ROOT）
    live_root2 = TEST_ROOT / "live-env-startup"
    port2 = free_port()
    log_p2 = BASE / "02-tests/auth07-live-env-startup.log"
    env2 = dict(os.environ)
    env2["JARVIS_TEST_ROOT"] = str(live_root2)
    cmd2 = [PY, "-X", "utf8", str(REMED / "app.py"), "--port", str(port2),
            "--no-browser", "--no-model"]
    with log_p2.open("w", encoding="utf-8", newline="\n") as lf:
        proc2 = subprocess.Popen(cmd2, cwd=str(REMED), env=env2,
                                 stdout=lf, stderr=subprocess.STDOUT)
        reachable2 = False
        for _ in range(90):
            if proc2.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port2}/api/auth/status", timeout=1) as resp:
                    reachable2 = resp.status == 200
                if reachable2:
                    break
            except Exception:
                time.sleep(0.25)
        if reachable2:
            req = urllib.request.Request(f"http://127.0.0.1:{port2}/api/shutdown", data=b"{}",
                                         headers={"Content-Type": "application/json"}, method="POST")
            try:
                urllib.request.urlopen(req, timeout=5).close()
            except Exception:
                pass
        try:
            proc2.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc2.terminate()
            proc2.wait(timeout=5)
    add("I-16", reachable2 and (live_root2 / "data/audit.jsonl").is_file(),
        {"port": port2, "reachable": reachable2, "returncode": proc2.returncode, "log": str(log_p2)})

    # 正式目录对照（零新增写入）
    formal_after = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    (BASE / "02-tests/auth07-formal-after.json").write_text(
        json.dumps(formal_after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    drifts = {d: {"added": sorted(set(formal_after[d]) - set(formal_before[d])),
                  "removed": sorted(set(formal_before[d]) - set(formal_after[d])),
                  "changed": [k for k in set(formal_before[d]) & set(formal_after[d])
                              if formal_before[d][k] != formal_after[d][k]]}
              for d in formal_before}
    audit_after_sha = sha256(PROD / "data/audit.jsonl")
    add("I-17", all(not any(v.values()) for v in drifts.values())
        and audit_after_sha == audit_sha_before,
        {"drifts": drifts, "audit_sha_before": audit_sha_before, "audit_sha_after": audit_after_sha})

    # 路径解析清单
    tr_inv = TEST_ROOT / "inventory"
    r = load_cfg_call(f"r'{REMED}'", f"test_root=r'{tr_inv}'")
    inv = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {}
    test_writes = sorted(p.relative_to(TEST_ROOT).as_posix() for p in TEST_ROOT.rglob("*") if p.is_file())
    out = {
        "schema": "dlos.round04-03.impl01.auth07-results.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tests_total": len(results),
        "tests_passed": sum(1 for x in results if x["status"] == "PASS"),
        "all_ok": all(x["status"] == "PASS" for x in results),
        "resolved_path_inventory": inv,
        "formal_directory_drift": drifts,
        "historical_audit_sha_unchanged": audit_after_sha == audit_sha_before,
        "test_root_written_files_count": len(test_writes),
        "test_root_written_files_sample": test_writes[:60],
        "checks": results,
    }
    (BASE / "evidence/auth07-test-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"total": len(results), "passed": out["tests_passed"],
                      "failed": [x["id"] for x in results if x["status"] != "PASS"],
                      "formal_drift": drifts, "audit_unchanged": out["historical_audit_sha_unchanged"]},
                     ensure_ascii=False, indent=2))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
