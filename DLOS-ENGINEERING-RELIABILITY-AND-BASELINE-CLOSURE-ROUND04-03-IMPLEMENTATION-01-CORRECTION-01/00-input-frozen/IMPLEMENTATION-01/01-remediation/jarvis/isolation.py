"""AUTH-07 · 测试环境数据与运行目录隔离（启动前硬检查）。

设计要点：
- 正式根目录固定为 E:\\Jarvis；正常生产启动行为不变。
- 测试模式由显式 JARVIS_TEST_ROOT / --test-root / [isolation] test_root 激活。
- 测试模式下全部可写路径统一派生自测试根，禁止任何默认回退到正式根。
- 所有路径先经 expandvars/expanduser + Path.resolve(strict=False) 规范化
  （消解 ..、相对路径、符号链接/目录联接），再执行边界检查；越界立即抛
  IsolationError，不创建目录、不写审计、不启动服务。
"""
from __future__ import annotations

import os
from pathlib import Path

PROD_ROOT = Path(r"E:\Jarvis").resolve()
ENV_TEST_ROOT = "JARVIS_TEST_ROOT"


class IsolationError(RuntimeError):
    """路径越界或隔离配置非法，必须在任何写入前终止启动。"""


def normalize(value: str | Path) -> Path:
    """规范化路径：展开变量与 ~，转为绝对路径并解析 .. 与符号链接。"""
    return Path(os.path.expandvars(os.path.expanduser(str(value)))).resolve(strict=False)


def is_within(child: str | Path, parent: str | Path) -> bool:
    c, p = normalize(child), normalize(parent)
    try:
        return c == p or c.is_relative_to(p)
    except Exception:
        return False


def effective_test_root(test_root: str | Path | None = None,
                        config_test_root: str | None = None) -> Path | None:
    """显式激活测试根；未激活返回 None（生产行为不变）。"""
    raw = test_root or os.environ.get(ENV_TEST_ROOT) or config_test_root
    if not raw or not str(raw).strip():
        return None
    return normalize(raw)


def enforce_isolation(paths, *, test_root: str | Path | None = None,
                      data_dir: str | Path | None = None,
                      config_source: str | Path | None = None) -> dict:
    """规范化和边界检查；测试模式越界时抛 IsolationError。

    返回机器可读的解析清单，供启动前日志与验收证据使用。
    """
    tr = effective_test_root(test_root)
    resolved = {name: normalize(p) for name, p in paths.writable_paths().items()}
    extra = {}
    if data_dir:
        extra["explicit_data_dir"] = normalize(data_dir)
    if config_source:
        extra["config_source"] = normalize(config_source)

    report = {
        "mode": "test" if tr is not None else "production",
        "prod_root": str(PROD_ROOT),
        "test_root": str(tr) if tr is not None else None,
        "resolved_paths": {k: str(v) for k, v in resolved.items()},
        "extra_paths": {k: str(v) for k, v in extra.items()},
        "boundary_check": "NOT_APPLICABLE_PRODUCTION_MODE",
        "violations": [],
    }
    if tr is None:
        return report

    violations = []
    if tr == PROD_ROOT or is_within(tr, PROD_ROOT) or is_within(PROD_ROOT, tr):
        violations.append(f"test_root_intersects_prod_root: {tr} vs {PROD_ROOT}")
    for name, path in resolved.items():
        if not is_within(path, tr):
            violations.append(f"{name}: {path} outside test_root {tr}")
    for name, path in extra.items():
        if name == "explicit_data_dir" and not is_within(path, tr):
            violations.append(f"{name}: {path} outside test_root {tr}")

    if violations:
        report["boundary_check"] = "REJECTED"
        report["violations"] = violations
        raise IsolationError("隔离边界检查失败，拒绝启动：\n  - " + "\n  - ".join(violations))
    report["boundary_check"] = "PASS"
    return report
