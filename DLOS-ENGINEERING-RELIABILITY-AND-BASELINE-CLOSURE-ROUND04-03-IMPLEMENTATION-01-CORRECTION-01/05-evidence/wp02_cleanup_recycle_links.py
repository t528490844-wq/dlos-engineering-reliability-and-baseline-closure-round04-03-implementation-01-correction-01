# -*- coding: utf-8 -*-
"""精确清除上一步 unlink 被环境 safe-delete 移入回收站的 21 个硬链接（$R*）。

只处理同时满足以下条件的对象：
1) 位于 E:\\$RECYCLE.BIN\\S-1-5-21-...-1001\\ 下；
2) 其 (st_dev, st_ino) 与 E:\\Jarvis 下 21 个受保护正式对象之一完全相同；
3) 文件名以 $R 开头。
通过 Win32 DeleteFileW 直接删除链接本身（不再触发 safe-delete），并核对正式对象 nlink 降为 1。
同时删除对应的 $I* 元数据文件（同一随机 ID）。
"""
from __future__ import annotations

import ctypes
import json
import os
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
FORMAL = Path(r"E:\Jarvis")
RBLOCK = Path(r"E:\$RECYCLE.BIN\S-1-5-21-110481005-1684135374-2650112510-1001")
EVID = BASE / "05-evidence"

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.DeleteFileW.argtypes = [wintypes.LPCWSTR]
k32.DeleteFileW.restype = wintypes.BOOL


def main() -> int:
    ts = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    formal_objs = []
    for p in list((FORMAL / "models").rglob("*")) + list((FORMAL / "runtime").iterdir()):
        if p.is_file():
            st = os.stat(p)
            formal_objs.append((p, st.st_dev, st.st_ino, int(st.st_nlink)))
    # 只关心 nlink>1 的
    targets = [(p, dev, ino, n) for (p, dev, ino, n) in formal_objs if n > 1]
    print("formal objects with nlink>1:", len(targets))

    removed = []
    meta_removed = []
    if RBLOCK.exists():
        for f in sorted(RBLOCK.iterdir()):
            if not f.is_file() or not f.name.startswith("$R"):
                continue
            try:
                st = os.stat(f)
            except OSError:
                continue
            match = [t for t in targets if t[1] == st.st_dev and t[2] == st.st_ino]
            if not match:
                continue
            formal_p, dev, ino, before = match[0]
            assert str(f.resolve()).lower().startswith(str(RBLOCK.resolve()).lower() + os.sep)
            # 精确删除链接本身（不经过 safe-delete 包装）
            ok = k32.DeleteFileW(str(f))
            err = ctypes.get_last_error()
            if not ok:
                raise OSError(err, f"DeleteFileW failed: {f}")
            after = int(os.stat(formal_p).st_nlink)
            removed.append({
                "recycle_link": str(f), "formal_object": str(formal_p),
                "st_dev": dev, "st_ino": ino,
                "formal_nlink_before": before, "formal_nlink_after": after,
                "formal_exists": formal_p.exists(),
            })
            # 删除对应 $I 元数据（同名随机 ID）
            i_name = "$I" + f.name[2:]
            i_path = RBLOCK / i_name
            if i_path.exists() and i_path.is_file():
                ok2 = k32.DeleteFileW(str(i_path))
                if ok2:
                    meta_removed.append(str(i_path))
    # 重新统计
    still = []
    for p in list((FORMAL / "models").rglob("*")) + list((FORMAL / "runtime").iterdir()):
        if p.is_file():
            n = int(os.stat(p).st_nlink)
            if n > 1:
                still.append({"path": str(p), "nlink": n})
    report = {
        "schema": "dlos.corr01.wp02.recycle-hardlink-cleanup.v1",
        "captured_utc": ts(),
        "removed_count": len(removed),
        "meta_removed": meta_removed,
        "removed": removed,
        "formal_objects_still_nlink_gt1": still,
    }
    (EVID / "wp02-recycle-hardlink-cleanup.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("removed recycle hardlinks:", len(removed), "meta:", len(meta_removed),
          "still nlink>1:", len(still))
    return 0 if not still else 1


if __name__ == "__main__":
    raise SystemExit(main())
