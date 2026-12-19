# -*- coding: utf-8 -*-
"""安全删除文件工具：默认通过 Windows SHFileOperationW 移至回收站，可选永久删除。"""

from __future__ import annotations

import ctypes
import os
import shutil
from ctypes import wintypes
from dataclasses import dataclass

# Windows Shell API 常量
FO_DELETE = 0x0003
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040
FOF_NOERRORUI = 0x0400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


@dataclass
class DeleteResult:
    path: str
    ok: bool
    mode: str  # "recycle" | "permanent"
    message: str


def _is_dangerous_root(path: str) -> bool:
    """防止误删驱动器根目录等危险路径。"""
    norm = os.path.abspath(path).rstrip("\\/")
    if not norm:
        return True
    drive, tail = os.path.splitdrive(norm)
    if drive and not tail:
        return True
    # 拒绝直接删除用户主目录或 Windows/Program Files 顶级目录
    protected = {
        os.path.abspath(os.environ.get("SystemRoot", r"C:\Windows")).rstrip("\\/").lower(),
        os.path.abspath(os.environ.get("ProgramFiles", r"C:\Program Files")).rstrip("\\/").lower(),
        os.path.abspath(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")).rstrip("\\/").lower(),
        os.path.abspath(os.path.expanduser("~")).rstrip("\\/").lower(),
    }
    return norm.lower() in protected


def move_to_recycle_bin(path: str) -> DeleteResult:
    """使用 Windows 原生 API 将文件或文件夹移至回收站。"""
    abs_path = os.path.abspath(path)
    if not os.path.exists(abs_path):
        return DeleteResult(abs_path, False, "recycle", "目标已不存在")
    if _is_dangerous_root(abs_path):
        return DeleteResult(abs_path, False, "recycle", "出于安全保护，拒绝删除系统或根目录")

    # pFrom 必须以双空字符结尾
    op = _SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = FO_DELETE
    op.pFrom = abs_path + "\0\0"
    op.pTo = None
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    op.fAnyOperationsAborted = False

    shell32 = ctypes.windll.shell32
    res = shell32.SHFileOperationW(ctypes.byref(op))
    if res == 0 and not op.fAnyOperationsAborted:
        return DeleteResult(abs_path, True, "recycle", "已移至回收站")
    return DeleteResult(abs_path, False, "recycle", f"回收站操作失败 (错误码 {res})")


def permanently_delete(path: str) -> DeleteResult:
    """永久删除文件或文件夹（仅在用户明确开启并二次确认后调用）。"""
    abs_path = os.path.abspath(path)
    if not os.path.exists(abs_path):
        return DeleteResult(abs_path, False, "permanent", "目标已不存在")
    if _is_dangerous_root(abs_path):
        return DeleteResult(abs_path, False, "permanent", "出于安全保护，拒绝删除系统或根目录")
    try:
        if os.path.isdir(abs_path) and not os.path.islink(abs_path):
            shutil.rmtree(abs_path)
        else:
            os.remove(abs_path)
        return DeleteResult(abs_path, True, "permanent", "已永久粉碎")
    except Exception as exc:
        return DeleteResult(abs_path, False, "permanent", f"删除失败: {exc}")


def delete_path(path: str, permanent: bool = False) -> DeleteResult:
    if permanent:
        return permanently_delete(path)
    return move_to_recycle_bin(path)
