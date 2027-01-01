# -*- coding: utf-8 -*-
"""WP02 · 通过 Win32 安全描述符直接设置/读取/恢复文件 DACL（不依赖 icacls/PowerShell）。

使用方式（仅在本轮独立工作区与已登记的目标上）：
    python wp02_acl.py get  <path>
    python wp02_acl.py deny <path> <hex_mask> [--inherit]
    python wp02_acl.py restore <path> <sddl>
"""
from __future__ import annotations

import ctypes
import re
import subprocess
import sys
from ctypes import wintypes

SE_FILE_OBJECT = 1
DACL_SECURITY_INFORMATION = 0x00000004
SDDL_REVISION_1 = 1

_adv = ctypes.WinDLL("advapi32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

_adv.GetNamedSecurityInfoW.argtypes = [
    wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
]
_adv.GetNamedSecurityInfoW.restype = wintypes.DWORD
_adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
    ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p,
]
_adv.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype = wintypes.BOOL
_adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p,
]
_adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
_adv.GetSecurityDescriptorDacl.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL),
    ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.BOOL),
]
_adv.GetSecurityDescriptorDacl.restype = wintypes.BOOL
_adv.SetNamedSecurityInfoW.argtypes = [
    wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
]
_adv.SetNamedSecurityInfoW.restype = wintypes.DWORD
_k32.LocalFree.argtypes = [ctypes.c_void_p]
_k32.LocalFree.restype = ctypes.c_void_p


def current_user_sid() -> str:
    out = subprocess.run(["whoami", "/user"], capture_output=True).stdout.decode("gbk", "replace")
    m = re.search(r"S-1-[0-9-]+", out)
    if not m:
        raise RuntimeError("无法解析当前用户 SID")
    return m.group(0)


def get_dacl_sddl(path: str) -> str:
    psd = ctypes.c_void_p()
    err = _adv.GetNamedSecurityInfoW(
        str(path), SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
        None, None, None, None, ctypes.byref(psd),
    )
    if err != 0:
        raise OSError(err, f"GetNamedSecurityInfoW failed for {path}")
    try:
        sptr = wintypes.LPWSTR()
        if not _adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            psd, SDDL_REVISION_1, DACL_SECURITY_INFORMATION, ctypes.byref(sptr), None
        ):
            raise OSError(ctypes.get_last_error(), "ConvertSecurityDescriptorToStringSecurityDescriptorW failed")
        try:
            return ctypes.wstring_at(sptr)
        finally:
            _k32.LocalFree(sptr)
    finally:
        _k32.LocalFree(psd)


def set_dacl_sddl(path: str, dacl_sddl: str) -> None:
    psd = ctypes.c_void_p()
    if not _adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        dacl_sddl, SDDL_REVISION_1, ctypes.byref(psd), None
    ):
        raise OSError(ctypes.get_last_error(), f"invalid SDDL: {dacl_sddl}")
    try:
        present = wintypes.BOOL()
        pdacl = ctypes.c_void_p()
        defaulted = wintypes.BOOL()
        if not _adv.GetSecurityDescriptorDacl(psd, ctypes.byref(present), ctypes.byref(pdacl), ctypes.byref(defaulted)):
            raise OSError(ctypes.get_last_error(), "GetSecurityDescriptorDacl failed")
        err = _adv.SetNamedSecurityInfoW(
            str(path), SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
            None, None, pdacl, None,
        )
        if err != 0:
            raise OSError(err, f"SetNamedSecurityInfoW failed for {path}")
    finally:
        _k32.LocalFree(psd)


def add_deny_ace(path: str, sid: str, mask: int, inherit: bool = False) -> str:
    cur = get_dacl_sddl(path)
    m = re.match(r"^(D:[A-Z]*)(.*)$", cur)
    if not m:
        raise ValueError(f"unexpected DACL SDDL: {cur}")
    flags, aces = m.group(1), m.group(2)
    inherit_str = "OICI" if inherit else ""
    ace = f"(D;{inherit_str};0x{mask:X};;;{sid})"
    if ace in aces:
        return cur
    new = flags + ace + aces
    set_dacl_sddl(path, new)
    return get_dacl_sddl(path)


def remove_deny_ace(path: str, sid: str, mask: int = 0, inherit: bool = False) -> str:
    """移除当前用户的前置 Deny ACE。

    Windows 会把 0x10006 之类的掩码规范化成 SDDL 简写（如 DCLCSD），
    因此不能按字面串匹配；这里按 ACE 结构移除属于该 SID 的 Deny ACE。
    （仅用于本轮登记对象；正式对象回滚使用保存的原始 SDDL 全量恢复。）
    """
    cur = get_dacl_sddl(path)
    m = re.match(r"^(D:[A-Z]*)(.*)$", cur)
    if not m:
        return cur
    flags, rest = m.group(1), m.group(2)
    aces = re.findall(r"\([^()]*\)", rest)
    kept = [a for a in aces
            if not (a.startswith("(D;") and a.rstrip(")").endswith(f";;;{sid}"))]
    new = flags + "".join(kept)
    if new != cur:
        set_dacl_sddl(path, new)
    return get_dacl_sddl(path)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "get":
        print(get_dacl_sddl(argv[2]))
    elif cmd == "deny":
        inherit = "--inherit" in argv
        print(add_deny_ace(argv[2], current_user_sid(), int(argv[3], 16), inherit))
    elif cmd == "restore":
        set_dacl_sddl(argv[2], argv[3])
        print(get_dacl_sddl(argv[2]))
    else:
        print("unknown command")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
