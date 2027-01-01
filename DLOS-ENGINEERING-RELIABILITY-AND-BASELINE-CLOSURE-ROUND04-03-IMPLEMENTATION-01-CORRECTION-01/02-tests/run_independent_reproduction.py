# -*- coding: utf-8 -*-
"""独立复现：冻结输入复制到独立目录，独立进程重跑 WP01 + WP02 测试并对照结果。

复现等级：同机独立目录/独立进程（same_machine_independent_directory），不等同跨环境复现。
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
REPRO = Path(r"E:\DLOS-CORR01-REPRO")
PY = sys.executable
sys.path.insert(0, str(WS / "01-remediation"))
from jarvis.isolation import remove_isolated_tree  # noqa: E402


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(p: Path) -> None:
    if p.exists():
        try:
            remove_isolated_tree(p, test_root="E:\\", required_prefix="DLOS-CORR01-REPRO")
        except Exception:
            pass
    for _ in range(15):
        if not p.exists():
            break
        time.sleep(0.2)


def main() -> int:
    t0 = time.time()
    clean(REPRO)
    REPRO.mkdir(parents=True)
    # 冻结输入复制（排除 .git 元数据与字节码缓存；源码/配置/测试逐字节一致）
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache")
    shutil.copytree(WS / "01-remediation", REPRO / "01-remediation", ignore=ignore)
    (REPRO / "02-tests").mkdir()
    for f in (WS / "02-tests").glob("*.py"):
        shutil.copyfile(f, REPRO / "02-tests" / f.name)
    (REPRO / "05-evidence").mkdir()
    for name in ("wp02_acl.py", "formal-root-before.json"):
        shutil.copyfile(WS / "05-evidence" / name, REPRO / "05-evidence" / name)
    (REPRO / "06-logs").mkdir()

    # 冻结代码/测试/配置身份
    frozen_identity = {
        "remediation_files": sum(1 for _ in (REPRO / "01-remediation").rglob("*") if _.is_file()),
        "config_sha256": sha256_file(REPRO / "01-remediation" / "config.toml"),
        "isolation_sha256": sha256_file(REPRO / "01-remediation" / "jarvis" / "isolation.py"),
        "launch_sha256": sha256_file(REPRO / "01-remediation" / "launch.pyw"),
        "gate_sha256": sha256_file(REPRO / "01-remediation" / ".uishot" / "gate_on_verify.py"),
        "test_wp01_sha256": sha256_file(REPRO / "02-tests" / "test_wp01_preflight_order.py"),
        "test_wp02_sha256": sha256_file(REPRO / "02-tests" / "test_wp02_write_block.py"),
    }
    env_info = {
        "host": platform.node(), "platform": platform.platform(),
        "python": sys.version, "cwd": str(REPRO), "user": os.environ.get("USERNAME", ""),
        "level": "same_machine_independent_directory",
        "note": "同机独立目录、独立进程复现；不是跨机器/跨环境复现",
    }

    results = {}
    for key, script in [("wp01", "test_wp01_preflight_order.py"), ("wp02", "test_wp02_write_block.py")]:
        log_path = REPRO / "06-logs" / f"repro-{key}.log"
        ts = time.time()
        with open(log_path, "w", encoding="utf-8") as lf:
            r = subprocess.run([PY, "-X", "utf8", f"02-tests/{script}"], cwd=str(REPRO),
                               stdout=lf, stderr=subprocess.STDOUT, timeout=500)
        tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
        results[key] = {"rc": r.returncode, "elapsed_s": round(time.time() - ts, 2), "log_tail": tail}

    orig_wp01 = json.loads((WS / "05-evidence" / "wp01-test-results.json").read_text(encoding="utf-8"))
    repro_wp01 = json.loads((REPRO / "05-evidence" / "wp01-test-results.json").read_text(encoding="utf-8"))
    orig_wp02 = json.loads((WS / "05-evidence" / "wp02-write-block-tests.json").read_text(encoding="utf-8"))
    repro_wp02 = json.loads((REPRO / "05-evidence" / "wp02-write-block-tests.json").read_text(encoding="utf-8"))

    cmp_wp01 = {
        "orig": {"total": orig_wp01["total"], "passed": orig_wp01["passed"], "all_ok": orig_wp01["all_ok"]},
        "repro": {"total": repro_wp01["total"], "passed": repro_wp01["passed"], "all_ok": repro_wp01["all_ok"]},
        "match": (orig_wp01["total"] == repro_wp01["total"]
                  and orig_wp01["passed"] == repro_wp01["passed"]
                  and orig_wp01["all_ok"] is True and repro_wp01["all_ok"] is True),
    }
    cmp_wp02 = {
        "orig": {"summary": orig_wp02["summary"], "all_ok": orig_wp02["all_ok"]},
        "repro": {"summary": repro_wp02["summary"], "all_ok": repro_wp02["all_ok"]},
        "match": (orig_wp02["summary"] == repro_wp02["summary"]
                  and orig_wp02["all_ok"] is True and repro_wp02["all_ok"] is True),
    }
    # 差异报告：列出所有差异字段
    diffs = []
    if not cmp_wp01["match"]:
        diffs.append({"test": "wp01", "detail": cmp_wp01})
    if not cmp_wp02["match"]:
        diffs.append({"test": "wp02", "detail": cmp_wp02})
    all_ok = (results["wp01"]["rc"] == 0 and results["wp02"]["rc"] == 0
              and cmp_wp01["match"] and cmp_wp02["match"])

    ev = {
        "schema": "dlos.corr01.independent-reproduction.v1",
        "captured_utc": utcnow(),
        "reproduction_level": "same_machine_independent_directory",
        "environment": env_info,
        "frozen_input_identity": frozen_identity,
        "repro_dir": str(REPRO),
        "total_elapsed_s": round(time.time() - t0, 2),
        "runs": results,
        "comparisons": {"wp01": cmp_wp01, "wp02": cmp_wp02},
        "diff_report": {"differences": diffs, "summary": "无差异" if not diffs else "存在差异，详见 differences"},
        "all_ok": all_ok,
    }
    (WS / "05-evidence" / "independent-reproduction.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"repro wp01={cmp_wp01['match']} wp02={cmp_wp02['match']} all_ok={all_ok} elapsed={ev['total_elapsed_s']}s")
    clean(REPRO)
    print(f"repro dir cleaned: {not REPRO.exists()}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
