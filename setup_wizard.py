# -*- coding: utf-8 -*-
"""
雷克顿桌宠 · 首次安装与本地资源向导（纯开源零侵权方案）：
1. 自动从 Riot 官方 DataDragon 下载技能图标与圆形头像；
2. 自动检测本机正版 LOL 客户端，一键只读提取全部原版国服中配语音与实机技能音效；
3. 一键打开 modelviewer.lol 导出页并自动监听「下载」文件夹，用户点下 Export .glb 后自动烘焙全部 15 套实机 3D 动画！
"""

from __future__ import annotations

import os
import threading
import time
import webbrowser
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

import setup_assets

WIZARD_QSS = """
QDialog {
    background-color: #17120e;
    color: #f6e7c3;
    font-family: "Microsoft YaHei";
}
QLabel {
    color: #f6e7c3;
}
QLabel#title {
    font-size: 20px;
    font-weight: bold;
    color: #ffd56b;
}
QLabel#subtitle {
    font-size: 12px;
    color: #c8b288;
}
QFrame#card {
    background-color: #231b14;
    border: 1px solid #6b5026;
    border-radius: 10px;
}
QPushButton {
    background-color: #36291d;
    color: #f7ead0;
    border: 1px solid #9f7937;
    border-radius: 6px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #4d3a27;
}
QPushButton:disabled {
    color: #7c6b53;
    border-color: #4b3a22;
}
QPushButton#primary {
    background-color: #9e241b;
    border: 1px solid #ff945e;
    color: #fff3d1;
    font-size: 14px;
    padding: 10px 22px;
}
QPushButton#primary:hover {
    background-color: #c13125;
}
QPushButton#primary:disabled {
    background-color: #3a2320;
    border-color: #5e3830;
    color: #8f746c;
}
QTextEdit {
    background-color: #120d0a;
    border: 1px solid #4d3a20;
    border-radius: 6px;
    color: #d9c6a0;
    font-family: "Consolas", "Microsoft YaHei";
    font-size: 11px;
}
QProgressBar {
    background-color: #120d0a;
    border: 1px solid #6b5026;
    border-radius: 5px;
    height: 10px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #d4a146;
    border-radius: 4px;
}
"""


class SetupWizardDialog(QDialog):
    log_signal = pyqtSignal(str)
    status_signal = pyqtSignal()
    busy_signal = pyqtSignal(bool, str)
    error_signal = pyqtSignal(str)
    baked_ok_signal = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("荒漠屠夫 · 雷克顿桌宠 — 本地资源准备向导")
        self.setStyleSheet(WIZARD_QSS)
        self.setMinimumWidth(620)
        self.setMinimumHeight(560)
        self.should_launch = False
        self._busy = False
        self._watching_downloads = False
        self._watch_start_ts = 0.0
        self._seen_glb: dict[str, tuple[int, float]] = {}
        self._lol_dir = setup_assets.find_local_lol_dir()

        self._build_ui()

        self.log_signal.connect(self._append_log)
        self.status_signal.connect(self._refresh_status)
        self.busy_signal.connect(self._set_busy)
        self.error_signal.connect(lambda m: QMessageBox.warning(self, "提示", m))
        self.baked_ok_signal.connect(self._on_glb_baked)

        # 下载目录自动监听定时器
        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(1500)
        self._watch_timer.timeout.connect(self._poll_downloads)

        self._refresh_status()

        # 若缺少图标，打开向导后自动静默拉取官方 DataDragon 图标
        if not setup_assets.has_icons():
            QTimer.singleShot(400, self._do_download_icons)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        t = QLabel("⚔️ 荒漠屠夫 · 雷克顿桌宠 — 实机资源准备")
        t.setObjectName("title")
        root.addWidget(t)

        sub = QLabel(
            "为避免版权侵权，本开源仓库不存储任何 Riot/腾讯游戏资产；"
            "以下 3 步全部在你的电脑本地完成，完成后即可直接启动原版实机造型与中配！"
        )
        sub.setObjectName("subtitle")
        sub.setWordWrap(True)
        root.addWidget(sub)

        # 卡片 1：3D 实机动画模型（核心）
        c1 = QFrame(); c1.setObjectName("card")
        l1 = QVBoxLayout(c1); l1.setContentsMargins(14, 12, 14, 12); l1.setSpacing(6)
        h1 = QHBoxLayout()
        lbl1 = QLabel("1. 实机 3D 动作模型（15 套召唤师峡谷原版动画）")
        lbl1.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.st_anim = QLabel("")
        h1.addWidget(lbl1); h1.addStretch(); h1.addWidget(self.st_anim)
        l1.addLayout(h1)

        tip1 = QLabel(
            "点下方按钮打开 modelviewer.lol 后只需 3 下：① 点右下角 Export → "
            "② 选 Entire File All Animations → ③ 点 Export .glb 保存。\n"
            "本向导会自动监听「下载」文件夹，下载完成立刻自动烘焙全部 15 套动画！"
        )
        tip1.setStyleSheet("color: #ccb892; font-size: 12px;")
        tip1.setWordWrap(True)
        l1.addWidget(tip1)

        b1 = QHBoxLayout()
        self.btn_open_mv = QPushButton("🌐 打开导出页并自动监听下载")
        self.btn_open_mv.clicked.connect(self._open_modelviewer)
        self.btn_pick_glb = QPushButton("选择已有 .glb 文件...")
        self.btn_pick_glb.clicked.connect(self._pick_glb)
        b1.addWidget(self.btn_open_mv)
        b1.addWidget(self.btn_pick_glb)
        b1.addStretch()
        l1.addLayout(b1)
        root.addWidget(c1)

        # 卡片 2：国服原版中配与实机技能音效
        c2 = QFrame(); c2.setObjectName("card")
        l2 = QVBoxLayout(c2); l2.setContentsMargins(14, 12, 14, 12); l2.setSpacing(6)
        h2 = QHBoxLayout()
        lbl2 = QLabel("2. 国服原版中配语音与技能音效")
        lbl2.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.st_audio = QLabel("")
        h2.addWidget(lbl2); h2.addStretch(); h2.addWidget(self.st_audio)
        l2.addLayout(h2)

        self.lbl_lol = QLabel("")
        self.lbl_lol.setStyleSheet("color: #ccb892; font-size: 12px;")
        self.lbl_lol.setWordWrap(True)
        l2.addWidget(self.lbl_lol)

        b2 = QHBoxLayout()
        self.btn_extract_vo = QPushButton("一键从本机 LOL 提取原版中配与音效")
        self.btn_extract_vo.clicked.connect(self._do_extract_audio)
        self.btn_pick_lol = QPushButton("指定客户端目录...")
        self.btn_pick_lol.clicked.connect(self._pick_lol_dir)
        self.btn_fallback_vo = QPushButton("无客户端：生成离线音效")
        self.btn_fallback_vo.clicked.connect(self._do_fallback_audio)
        b2.addWidget(self.btn_extract_vo)
        b2.addWidget(self.btn_pick_lol)
        b2.addWidget(self.btn_fallback_vo)
        l2.addLayout(b2)
        root.addWidget(c2)

        # 卡片 3：官方技能图标与桌面快捷方式
        c3 = QFrame(); c3.setObjectName("card")
        l3 = QHBoxLayout(c3); l3.setContentsMargins(14, 10, 14, 10)
        lbl3 = QLabel("3. 技能图标与头像（Riot 官方 DataDragon 公开接口）")
        lbl3.setStyleSheet("font-size: 13px; font-weight: bold;")
        self.st_icons = QLabel("")
        self.btn_icons = QPushButton("重新获取图标")
        self.btn_icons.clicked.connect(self._do_download_icons)
        l3.addWidget(lbl3); l3.addStretch(); l3.addWidget(self.st_icons); l3.addWidget(self.btn_icons)
        root.addWidget(c3)

        # 进度条与日志
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        root.addWidget(self.progress)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(110)
        root.addWidget(self.log_box, 1)

        # 底部操作栏
        foot = QHBoxLayout()
        self.btn_shortcut = QPushButton("创建桌面快捷方式")
        self.btn_shortcut.clicked.connect(lambda: setup_assets.create_desktop_shortcut(log=self.log_signal.emit))
        self.btn_launch = QPushButton("🚀 启动雷克顿桌宠")
        self.btn_launch.setObjectName("primary")
        self.btn_launch.clicked.connect(self._launch_now)
        foot.addWidget(self.btn_shortcut)
        foot.addStretch()
        foot.addWidget(self.btn_launch)
        root.addLayout(foot)

    def _append_log(self, msg: str) -> None:
        self.log_box.append(msg)

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.progress.setRange(0, 0 if busy else 1)
        self.progress.setValue(0 if busy else 1)
        for btn in (self.btn_open_mv, self.btn_pick_glb, self.btn_extract_vo, self.btn_pick_lol, self.btn_fallback_vo, self.btn_icons):
            btn.setEnabled(not busy)
        if text:
            self._append_log(text)
        self._refresh_status()

    def _refresh_status(self) -> None:
        anim_ok = setup_assets.has_real_anims()
        audio_ok = setup_assets.has_audio()
        icon_ok = setup_assets.has_icons()

        self.st_anim.setText("✅ 已就绪" if anim_ok else ("👀 等待下载 renekton.glb..." if self._watching_downloads else "⏳ 待导入"))
        self.st_anim.setStyleSheet(f"color: {'#7ce895' if anim_ok else '#ffd166'}; font-weight: bold;")

        self.st_audio.setText("✅ 已就绪" if audio_ok else "⏳ 待准备")
        self.st_audio.setStyleSheet(f"color: {'#7ce895' if audio_ok else '#ffd166'}; font-weight: bold;")

        self.st_icons.setText("✅ 已就绪" if icon_ok else "⏳ 待下载")
        self.st_icons.setStyleSheet(f"color: {'#7ce895' if icon_ok else '#ffd166'}; font-weight: bold;")

        if self._lol_dir:
            self.lbl_lol.setText(f"已检测到本机客户端：{self._lol_dir}（严格只读读取，不修改任何游戏文件）")
            self.btn_extract_vo.setEnabled(not self._busy)
        else:
            self.lbl_lol.setText("未自动检测到 LOL 客户端。若已安装请点「指定客户端目录...」，否则可点「生成离线音效」。")
            self.btn_extract_vo.setEnabled(False)

        self.btn_launch.setEnabled(anim_ok and not self._busy)

    def _open_modelviewer(self) -> None:
        self._watching_downloads = True
        self._watch_start_ts = time.time() - 5.0
        dl = Path.home() / "Downloads"
        self._seen_glb.clear()
        if dl.exists():
            for p in dl.glob("*.glb"):
                st = p.stat()
                self._seen_glb[str(p)] = (st.st_size, st.st_mtime)
        webbrowser.open(setup_assets.MODELVIEWER_URL)
        self._append_log("已打开导出页，正在自动监听「下载」文件夹中的 renekton.glb ...")
        self._watch_timer.start()
        self._refresh_status()

    def _poll_downloads(self) -> None:
        if self._busy or not self._watching_downloads:
            return
        dl = Path.home() / "Downloads"
        if not dl.exists():
            return
        for p in dl.glob("*.glb"):
            if "renekton" not in p.name.lower():
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            prev = self._seen_glb.get(str(p))
            if st.st_mtime >= self._watch_start_ts and st.st_size > 200_000:
                # 确认文件不再变化（下载完毕）
                if prev and prev[0] == st.st_size and time.time() - st.st_mtime > 1.2:
                    self._watching_downloads = False
                    self._watch_timer.stop()
                    self._append_log(f"检测到下载完成：{p.name}（{st.st_size // 1024} KB），开始自动烘焙！")
                    self._start_bake(p)
                    return
                self._seen_glb[str(p)] = (st.st_size, st.st_mtime)

    def _pick_glb(self) -> None:
        fp, _ = QFileDialog.getOpenFileName(self, "选择导出的 renekton.glb 文件", str(Path.home() / "Downloads"), "GLB Model (*.glb)")
        if fp:
            self._watching_downloads = False
            self._watch_timer.stop()
            self._start_bake(Path(fp))

    def _start_bake(self, glb_path: Path) -> None:
        def worker() -> None:
            self.busy_signal.emit(True, f"开始烘焙 {glb_path.name} ...")
            try:
                setup_assets.bake_glb(glb_path, log=self.log_signal.emit)
                setup_assets.create_desktop_shortcut(log=self.log_signal.emit)
                self.baked_ok_signal.emit()
            except Exception as exc:
                self.error_signal.emit(str(exc))
                self.log_signal.emit(f"[错误] {exc}")
            finally:
                self.busy_signal.emit(False, "")
        threading.Thread(target=worker, daemon=True).start()

    def _on_glb_baked(self) -> None:
        self._refresh_status()
        self._append_log("🎉 实机 3D 动画已全部就绪！点击右下角「启动雷克顿桌宠」即可体验。")

    def _pick_lol_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择英雄联盟安装根目录（含 Game 文件夹）")
        if d:
            self._lol_dir = Path(d)
            self._refresh_status()

    def _do_extract_audio(self) -> None:
        if not self._lol_dir:
            return
        lol = self._lol_dir

        def worker() -> None:
            self.busy_signal.emit(True, "开始从本机客户端提取原版中配与实机音效...")
            try:
                # 若缺少 zstandard / xxhash 自动提示或安装
                import importlib.util
                missing = [m for m in ("zstandard", "xxhash") if importlib.util.find_spec(m) is None]
                if missing:
                    self.log_signal.emit(f"正在安装提取依赖：{', '.join(missing)} ...")
                    import subprocess, sys
                    subprocess.run([sys.executable, "-m", "pip", "install", *missing, "--quiet"], check=True)
                import extract_local_audio
                extract_local_audio.extract_all(lol, log=self.log_signal.emit)
                # 补充拖拽/爆碎 2 个程序化 UI 音效
                import build_audio
                if not (setup_assets.AUDIO_DIR / "sfx_drag.wav").exists():
                    self.log_signal.emit("补充拖拽与爆碎交互音效...")
                    tmp_s = setup_assets.AUDIO_DIR / "sfx_drag.wav"
                    if not tmp_s.exists():
                        # 仅写缺失的 sfx_drag 与 sfx_shred_pop
                        import numpy as np, math
                        t = np.linspace(0, 0.16, int(build_audio.SR * 0.16), endpoint=False, dtype=np.float32)
                        build_audio._write_wav(tmp_s, np.sin(2 * math.pi * np.cumsum(160 - 70 * (t / 0.16)) / build_audio.SR) * np.exp(-t * 14) * 0.55)
                    tmp_p = setup_assets.AUDIO_DIR / "sfx_shred_pop.wav"
                    if not tmp_p.exists():
                        import numpy as np, math
                        t = np.linspace(0, 0.22, int(build_audio.SR * 0.22), endpoint=False, dtype=np.float32)
                        pop = np.sin(2 * math.pi * np.cumsum(320 * np.exp(-t * 18)) / build_audio.SR) * np.exp(-t * 16) * 0.65
                        paper = (build_audio._moving_avg(build_audio._noise(len(t), 606), 2) - build_audio._moving_avg(build_audio._noise(len(t), 606), 10)) * np.exp(-t * 15) * 1.4
                        build_audio._write_wav(tmp_p, (pop + paper) * 0.68)
            except Exception as exc:
                self.error_signal.emit(str(exc))
                self.log_signal.emit(f"[错误] {exc}")
            finally:
                self.busy_signal.emit(False, "")
        threading.Thread(target=worker, daemon=True).start()

    def _do_fallback_audio(self) -> None:
        def worker() -> None:
            self.busy_signal.emit(True, "开始生成离线程序化音效...")
            try:
                setup_assets.ensure_audio_fallback(with_tts=True, log=self.log_signal.emit)
            except Exception as exc:
                self.error_signal.emit(str(exc))
            finally:
                self.busy_signal.emit(False, "")
        threading.Thread(target=worker, daemon=True).start()

    def _do_download_icons(self) -> None:
        def worker() -> None:
            self.busy_signal.emit(True, "正在获取官方技能图标...")
            try:
                setup_assets.download_official_icons(log=self.log_signal.emit)
            except Exception as exc:
                self.log_signal.emit(f"[提示] 图标获取跳过：{exc}")
            finally:
                self.busy_signal.emit(False, "")
        threading.Thread(target=worker, daemon=True).start()

    def _launch_now(self) -> None:
        self.should_launch = True
        self._watch_timer.stop()
        self.accept()


def run_wizard() -> bool:
    app = QApplication.instance()
    owns = app is None
    if owns:
        app = QApplication([])
    dlg = SetupWizardDialog()
    dlg.exec()
    return dlg.should_launch


if __name__ == "__main__":
    raise SystemExit(0 if run_wizard() else 1)
