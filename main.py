# -*- coding: utf-8 -*-
"""荒漠屠夫 · 雷克顿桌宠 启动入口。"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QMessageBox

# 确保导入路径始终指向脚本所在目录
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pet_window import RenektonPetWindow


def _acquire_single_instance_mutex() -> bool:
    """防止重复启动多个雷克顿实例（Windows 命名互斥体）。"""
    try:
        kernel32 = ctypes.windll.kernel32
        mutex = kernel32.CreateMutexW(None, False, "RenektonDesktopPet_SingleInstance_v1")
        if not mutex:
            return True
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return False
        # 保持句柄存活直至进程结束
        _acquire_single_instance_mutex._handle = mutex  # type: ignore[attr-defined]
        return True
    except Exception:
        return True


def main() -> int:
    if not _acquire_single_instance_mutex():
        return 0

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("荒漠屠夫 · 雷克顿桌宠")

    try:
        import setup_assets
        # 若尚未准备真实 3D 实机动画，弹出可视化安装向导（零版权依赖、自动监听下载与提取本机语音）
        if not setup_assets.has_real_anims():
            from setup_wizard import SetupWizardDialog
            wiz = SetupWizardDialog()
            wiz.exec()
            if not wiz.should_launch or not setup_assets.has_real_anims():
                return 0
        pet = RenektonPetWindow(initial_scale=175)
    except Exception as exc:
        QMessageBox.critical(None, "雷克顿桌宠启动失败", str(exc))
        return 1

    pet.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
