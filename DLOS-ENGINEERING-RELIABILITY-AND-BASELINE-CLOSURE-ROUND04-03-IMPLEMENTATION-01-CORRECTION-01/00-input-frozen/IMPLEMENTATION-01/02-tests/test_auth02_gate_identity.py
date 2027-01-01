"""AUTH-02 门禁工程身份头验证：干净/非干净/未跟踪/git不可用/真实14项门禁。"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
REMED = BASE / "01-remediation"
TMP = BASE / "02-tests/test-root-auth02"
GATE_ROOT = Path(r"E:\DLOS-IMPL01-GATE-TEST")
PROD = Path(r"E:\Jarvis")
PY = sys.executable
EXPECTED_HEAD = "e0171d8d45b189ed1034cab2a69570ecee786b44"
EXPECTED_TAG_COMMIT = "6be35dc0552ed5daf01a59b7eec2023b00fc3d7f"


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


def load_gate_module():
    sys.path.insert(0, str(REMED))
    spec = importlib.util.spec_from_file_location("gate_on_verify_under_test",
                                                  REMED / ".uishot/gate_on_verify.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(repo: Path, *args):
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def main():
    results = []
    formal_before = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    audit_sha_before = sha256(PROD / "data/audit.jsonl")

    def add(cid, ok, detail):
        results.append({"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})

    gate = load_gate_module()
    TMP.mkdir(parents=True, exist_ok=True)

    # 干净仓库
    clean = TMP / "clean-repo"
    if clean.exists():
        shutil.rmtree(clean)
    (clean / "jarvis").mkdir(parents=True)
    (clean / "tests").mkdir()
    (clean / "jarvis/__init__.py").write_text('__version__ = "0.35.8"\n', encoding="utf-8")
    (clean / "config.toml").write_text('[security]\nrequire_auth = false\n', encoding="utf-8")
    (clean / "app.py").write_text("print('app')\n", encoding="utf-8")
    (clean / "tests/test_x.py").write_text("assert True\n", encoding="utf-8")
    git(clean, "init", "-q")
    git(clean, "config", "user.email", "test@example.com")
    git(clean, "config", "user.name", "test")
    git(clean, "add", ".")
    git(clean, "commit", "-q", "-m", "init")
    git(clean, "tag", "v0.35.8")
    ident_clean = gate.capture_engineering_identity(clean)
    add("G-01", ident_clean["workspace_clean"] is True
        and ident_clean["tracked_diff_status"] == "clean"
        and ident_clean["untracked_file_count"] == 0
        and ident_clean["tag_equals_head"] is True,
        {k: ident_clean[k] for k in ("git_head", "branch", "workspace_clean",
                                     "tracked_diff_status", "untracked_file_count", "tag_equals_head")})

    # 非干净工作区
    (clean / "jarvis/__init__.py").write_text('__version__ = "0.35.8"\n# dirty\n', encoding="utf-8")
    ident_dirty = gate.capture_engineering_identity(clean)
    add("G-02", ident_dirty["workspace_clean"] is False
        and ident_dirty["tracked_diff_status"].startswith("dirty"),
        {k: ident_dirty[k] for k in ("workspace_clean", "tracked_diff_status", "tracked_diff_sha256")})

    # 未跟踪文件必须显式出现
    (clean / "untracked-note.txt").write_text("hello\n", encoding="utf-8")
    ident_untracked = gate.capture_engineering_identity(clean)
    add("G-03", ident_untracked["untracked_file_count"] == 1
        and "untracked-note.txt" in ident_untracked["untracked_sample"],
        {k: ident_untracked[k] for k in ("untracked_file_count", "untracked_sample",
                                         "untracked_list_sha256")})

    # 隔离副本真实身份：HEAD 与 tag 明确区分
    ident_remed = gate.capture_engineering_identity(REMED)
    add("G-04", ident_remed["git_head"] == EXPECTED_HEAD
        and ident_remed["branch"] == "master"
        and ident_remed["nearest_tag"] == "v0.35.8"
        and ident_remed["nearest_tag_commit"] == EXPECTED_TAG_COMMIT
        and ident_remed["tag_equals_head"] is False
        and ident_remed["head_commits_ahead_of_tag"] == "5"
        and ident_remed["version_string"] == "0.35.8"
        and ident_remed["workspace_clean"] is False
        and ident_remed["untracked_file_count"] == 1
        and ident_remed["untracked_sample"] == ["jarvis/isolation.py"],
        {k: ident_remed[k] for k in ("git_head", "branch", "nearest_tag", "nearest_tag_commit",
                                     "tag_equals_head", "head_commits_ahead_of_tag",
                                     "version_string", "workspace_clean", "tracked_diff_status",
                                     "untracked_file_count", "untracked_sample")})

    # 非 git 目录：无法取得字段必须显式标注 UNAVAILABLE
    nogit = TMP / "no-git"
    nogit.mkdir(parents=True, exist_ok=True)
    (nogit / "jarvis").mkdir(exist_ok=True)
    (nogit / "jarvis/__init__.py").write_text('__version__ = "0.35.8"\n', encoding="utf-8")
    ident_nogit = gate.capture_engineering_identity(nogit)
    add("G-05", str(ident_nogit["git_head"]).startswith("UNAVAILABLE")
        and ident_nogit["workspace_clean"] == "UNAVAILABLE(git status)"
        and len(ident_nogit["unavailable_fields"]) > 0,
        {k: ident_nogit[k] for k in ("git_head", "branch", "workspace_clean", "unavailable_fields")})

    # 快照摘要可独立复算
    recomputed = gate.code_snapshot(REMED)["digest_sha256"]
    add("G-06", ident_remed["test_code_snapshot"]["digest_sha256"] == recomputed,
        {"identity_snapshot": ident_remed["test_code_snapshot"], "recomputed": recomputed})

    # 结束收口不得改写开始身份
    before_head = ident_remed["git_head"]
    before_snap = json.dumps(ident_remed["test_code_snapshot"], sort_keys=True)
    snap_ok = gate.finalize_identity(ident_remed)
    add("G-07", snap_ok and ident_remed["git_head"] == before_head
        and json.dumps(ident_remed["test_code_snapshot"], sort_keys=True) == before_snap
        and ident_remed["end_time_utc"] is not None,
        {"end_time_utc": ident_remed["end_time_utc"], "end_snapshot_match": ident_remed["end_snapshot_match"]})

    # 真实 14 项门禁（独立测试根 E:\DLOS-IMPL01-GATE-TEST，只读硬链接模型/运行时）
    ident_out = BASE / "evidence/gate-identity-run.json"
    log_p = BASE / "02-tests/auth02-gate-run.log"
    env = dict(os.environ)
    env["JARVIS_TEST_ROOT"] = str(GATE_ROOT)
    env["JARVIS_GATE_IDENTITY_OUT"] = str(ident_out)
    env.setdefault("JARVIS_DEPS", r"E:\0\pydeps")
    with log_p.open("w", encoding="utf-8", newline="\n") as lf:
        pr = subprocess.run([PY, "-X", "utf8", str(REMED / ".uishot/gate_on_verify.py")],
                            cwd=str(REMED), env=env, stdout=lf, stderr=subprocess.STDOUT,
                            timeout=600)
    log_text = log_p.read_text(encoding="utf-8", errors="replace")
    ident_run = json.loads(ident_out.read_text(encoding="utf-8")) if ident_out.is_file() else {}
    cfg_sha = sha256(REMED / "config.toml")
    run_ok = (pr.returncode == 0 and "通过 14 / 14" in log_text
              and ident_run.get("git_head") == EXPECTED_HEAD
              and ident_run.get("nearest_tag_commit") == EXPECTED_TAG_COMMIT
              and ident_run.get("tag_equals_head") is False
              and ident_run.get("test_code_snapshot", {}).get("digest_sha256") == recomputed
              and ident_run.get("test_config_identity", {}).get("template_config_sha256") == cfg_sha
              and ident_run.get("test_config_identity", {}).get("require_auth") is True
              and ident_run.get("end_snapshot_match") is True
              and ident_run.get("start_time_utc") and ident_run.get("end_time_utc"))
    add("G-08", run_ok, {"returncode": pr.returncode,
                         "log": str(log_p),
                         "identity_json": str(ident_out),
                         "log_has_14_of_14": "通过 14 / 14" in log_text,
                         "start": ident_run.get("start_time_utc"),
                         "end": ident_run.get("end_time_utc"),
                         "snapshot_match": ident_run.get("end_snapshot_match"),
                         "config_sha_matches": ident_run.get("test_config_identity", {}).get("template_config_sha256") == cfg_sha})

    # 开发配置未被污染
    dev_cfg = (REMED / "config.toml").read_text(encoding="utf-8")
    add("G-09", "require_auth = false" in dev_cfg,
        {"remediated_config_require_auth_false_preserved": "require_auth = false" in dev_cfg,
         "config_sha256": cfg_sha})

    formal_after = {d: hash_tree(PROD / d) for d in ("data", "browser-profile", "runtime")}
    drifts = {d: {"added": sorted(set(formal_after[d]) - set(formal_before[d])),
                  "removed": sorted(set(formal_before[d]) - set(formal_after[d])),
                  "changed": [k for k in set(formal_before[d]) & set(formal_after[d])
                              if formal_before[d][k] != formal_after[d][k]]} for d in formal_before}
    audit_unchanged = sha256(PROD / "data/audit.jsonl") == audit_sha_before
    add("G-10", all(not any(v.values()) for v in drifts.values()) and audit_unchanged,
        {"drifts": drifts, "audit_unchanged": audit_unchanged})

    out = {
        "schema": "dlos.round04-03.impl01.auth02-results.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tests_total": len(results),
        "tests_passed": sum(1 for x in results if x["status"] == "PASS"),
        "all_ok": all(x["status"] == "PASS" for x in results),
        "gate_run": {"returncode": pr.returncode, "log": str(log_p),
                     "identity_json": str(ident_out),
                     "tests_in_gate": 14},
        "formal_directory_drift": drifts,
        "checks": results,
    }
    (BASE / "evidence/auth02-test-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"total": len(results), "passed": out["tests_passed"],
                      "failed": [x["id"] for x in results if x["status"] != "PASS"],
                      "gate_returncode": pr.returncode,
                      "formal_drift": drifts, "audit_unchanged": audit_unchanged},
                     ensure_ascii=False, indent=2))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
