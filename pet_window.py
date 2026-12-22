# -*- coding: utf-8 -*-
"""雷克顿桌宠主窗口：播放官方实机多帧骨骼动画、台词与配音、拖拽文件用 W 技能摧毁。"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

from PyQt6.QtCore import (
    QFileInfo,
    QMimeData,
    QPoint,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QUrl,
)
from PyQt6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QGuiApplication,
    QIcon,
    QMouseEvent,
    QPainter,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from file_destroyer import DeleteResult, delete_path
from quotes import CATEGORIES, QUOTE_CLIPS
from vfx import (
    Afterimage,
    FloatingText,
    Particle,
    ShockwaveRing,
    SlashArc,
    TargetFileCard,
    draw_drop_zone,
    draw_fury_bar,
    draw_speech_bubble,
    draw_ult_aura,
)

BASE_DIR = Path(__file__).resolve().parent
ANIM_DIR = BASE_DIR / "assets" / "anims"
AUDIO_DIR = BASE_DIR / "assets" / "audio"
ICON_DIR = BASE_DIR / "assets" / "icons"

MENU_QSS = """
QMenu {
    background-color: #1c1510;
    color: #f6e7c3;
    border: 2px solid #c99a44;
    border-radius: 8px;
    padding: 6px 4px;
    font-family: "Microsoft YaHei";
    font-size: 13px;
}
QMenu::item {
    padding: 6px 24px 6px 14px;
    border-radius: 5px;
    margin: 1px 4px;
}
QMenu::item:selected {
    background-color: #6b2618;
    color: #ffe8a3;
}
QMenu::item:disabled {
    color: #7d6d55;
}
QMenu::separator {
    height: 1px;
    background-color: #634b25;
    margin: 5px 12px;
}
"""

DIALOG_QSS = """
QDialog {
    background-color: #1b140f;
    border: 2px solid #d4a146;
    border-radius: 10px;
}
QLabel {
    color: #f7ead0;
    font-family: "Microsoft YaHei";
}
QCheckBox {
    color: #d8c298;
    font-family: "Microsoft YaHei";
    font-size: 12px;
}
QPushButton {
    font-family: "Microsoft YaHei";
    font-size: 13px;
    font-weight: bold;
    border-radius: 6px;
    padding: 7px 16px;
    border: 1px solid #8a6932;
}
QPushButton#chopBtn {
    background-color: #9e241b;
    color: #fff3d1;
    border: 1px solid #ff8c5a;
}
QPushButton#chopBtn:hover {
    background-color: #c23024;
}
QPushButton#cancelBtn {
    background-color: #30261d;
    color: #e6d5b2;
}
QPushButton#cancelBtn:hover {
    background-color: #463729;
}
"""


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    for unit in ("KB", "MB", "GB"):
        num_bytes /= 1024.0
        if num_bytes < 1024.0:
            return f"{num_bytes:.1f} {unit}"
    return f"{num_bytes / 1024.0:.1f} TB"


class ConfirmChopDialog(QDialog):
    """恕瑞玛风格确认框：防止误删文件。"""

    def __init__(self, parent: QWidget, paths: list[str], permanent: bool, empowered: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle("冷酷捕猎 — 确认摧毁")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
        )
        self.setStyleSheet(DIALOG_QSS)
        self.setMinimumWidth(340)
        self.setMaximumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("强化红怒 W 斩碎！" if empowered else "用 W「冷酷捕猎」摧毁目标？")
        title.setStyleSheet(
            f"font-size: 15px; font-weight: bold; color: {'#ff7b54' if empowered or permanent else '#ffd466'};"
        )
        layout.addWidget(title)

        lines = []
        total_size = 0
        for p in paths:
            try:
                if os.path.isfile(p):
                    total_size += os.path.getsize(p)
            except OSError:
                pass
        for p in paths[:6]:
            tag = "[文件夹] " if os.path.isdir(p) else ""
            lines.append(f"• {tag}{os.path.basename(p) or p}")
        if len(paths) > 6:
            lines.append(f"…… 等共 {len(paths)} 个目标")
        preview = "\n".join(lines)
        if total_size > 0:
            preview += f"\n\n大小约：{_format_size(total_size)}"

        info = QLabel(preview)
        info.setWordWrap(True)
        info.setStyleSheet(
            "background-color: #281e17; border: 1px solid #594326; border-radius: 6px; padding: 8px; font-size: 12px;"
        )
        layout.addWidget(info)

        if permanent:
            mode_lbl = QLabel("⚠️ 当前为「永久删除」模式，粉碎后无法从回收站恢复！")
            mode_lbl.setStyleSheet("color: #ff6250; font-size: 12px; font-weight: bold;")
        else:
            mode_lbl = QLabel("🛡️ 安全模式：目标将被移至 Windows 回收站，随时可恢复。")
            mode_lbl.setStyleSheet("color: #8ee09e; font-size: 12px;")
        mode_lbl.setWordWrap(True)
        layout.addWidget(mode_lbl)

        self.skip_cb = QCheckBox("回收站模式下不再弹出确认（可直接右键恢复）")
        if not permanent:
            layout.addWidget(self.skip_cb)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("算了")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.clicked.connect(self.reject)
        chop_btn = QPushButton("永久粉碎！" if permanent else "W 斩碎！(进回收站)")
        chop_btn.setObjectName("chopBtn")
        chop_btn.setDefault(True)
        chop_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(chop_btn)
        layout.addLayout(btns)


class AnimClip:
    """单套官方实机动作帧序列。"""

    def __init__(self, frames_left: list[QPixmap], frames_right: list[QPixmap], duration: float, loop: bool) -> None:
        self.frames_left = frames_left
        self.frames_right = frames_right
        self.duration = max(0.1, duration)
        self.loop = loop

    def frame_at(self, t: float, facing: int) -> QPixmap:
        pool = self.frames_left if facing < 0 else self.frames_right
        n = len(pool)
        if n == 1:
            return pool[0]
        if self.loop:
            u = (t % self.duration) / self.duration
            idx = int(u * n) % n
        else:
            u = max(0.0, min(0.9999, t / self.duration))
            idx = int(u * n)
        return pool[idx]


class RenektonAudio:
    """音效与中文配音播放器。"""

    def __init__(self, parent: QWidget) -> None:
        self.enabled = True
        self.volume = 0.85

        self._sfx: dict[str, QSoundEffect] = {}
        for wav in AUDIO_DIR.glob("sfx_*.wav"):
            eff = QSoundEffect(parent)
            eff.setSource(QUrl.fromLocalFile(str(wav)))
            eff.setVolume(self.volume)
            self._sfx[wav.stem] = eff

        self._voice_out = QAudioOutput(parent)
        self._voice_out.setVolume(self.volume)
        self._voice_player = QMediaPlayer(parent)
        self._voice_player.setAudioOutput(self._voice_out)

    def set_volume(self, vol: float) -> None:
        self.volume = max(0.0, min(1.0, vol))
        self._voice_out.setVolume(self.volume)
        for eff in self._sfx.values():
            eff.setVolume(self.volume)

    def play_sfx(self, name: str) -> None:
        if not self.enabled:
            return
        eff = self._sfx.get(name)
        if eff is not None:
            eff.play()

    def play_voice(self, clip_id: str) -> None:
        if not self.enabled:
            return
        # 优先读取本地原版音频 (.ogg / .wav)，若无则回退至程序生成的 .mp3
        for ext in (".ogg", ".wav", ".mp3"):
            fp = AUDIO_DIR / f"vo_{clip_id}{ext}"
            if fp.exists():
                self._voice_player.stop()
                self._voice_player.setSource(QUrl.fromLocalFile(str(fp)))
                self._voice_player.play()
                return


class RenektonPetWindow(QWidget):
    """官方实机动画版雷克顿透明桌面宠物主窗口。"""

    def __init__(self, initial_scale: int = 175) -> None:
        super().__init__()
        self.setWindowTitle("荒漠屠夫 · 雷克顿桌宠")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAcceptDrops(True)

        # 配置项 (pet_size 代表角色可见身高参考值；实际绘制框按帧余量放大 1.92 倍)
        self.pet_size = initial_scale
        self.auto_patrol = True
        self.always_on_top = True
        self.permanent_delete = False
        self.confirm_delete = True

        # 加载官方实机多帧动画条
        self.anims: dict[str, AnimClip] = {}
        self.frame_size = 360
        self.foot_ratio = 264.0 / 360.0
        self._load_anims()

        # 加载官方技能图标
        self.icons: dict[str, QIcon] = {}
        for key in ("skill_p", "skill_q", "skill_w", "skill_e", "skill_r", "renekton_circle_0"):
            ip = ICON_DIR / f"{key}.png"
            if ip.exists():
                self.icons[key] = QIcon(str(ip))

        self.audio = RenektonAudio(self)
        self.icon_provider = QFileIconProvider()
        self._busy_task = False

        # 状态机
        self.state = "idle"  # idle|walk|q_spin|w_attack|e_dash|r_ult|emote|sleep|drag
        self.cur_anim = "idle1"
        self.state_timer = 0.0
        self.state_duration = 0.0
        self.facing = -1  # -1 朝左, +1 朝右
        self.time_s = 0.0
        self.inactivity_s = 0.0
        self.next_decision_s = 4.5
        self.next_idle_quote_s = 14.0
        self.walk_vx = 0.0
        self.dash_vx = 0.0
        self.dash_afterimage_t = 0.0
        self.sleep_zzz_t = 0.0

        # 怒气 & 大招系统
        self.fury = 25.0
        self.ult_remaining = 0.0
        self.ult_scale = 1.0

        # 拖拽状态
        self._dragging = False
        self._drag_press_global = QPoint()
        self._drag_offset = QPoint()
        self._drag_moved = False
        self._drag_last_x = 0
        self._drag_tilt = 0.0
        self._drop_hover = False

        # W 技能动画与文件摧毁队列
        self._destroy_queue: deque[str] = deque()
        self._batch_total = 0
        self._batch_ok = 0
        self._batch_fail = 0
        self._target_card: TargetFileCard | None = None
        self._w_step = 0
        self._w_empowered = False
        self._w_is_demo = False
        self._w_pending_path: str | None = None
        self._w_lunge_offset = 0.0
        self._shake_amp = 0.0
        self._pending_delete_result: DeleteResult | None = None

        # 气泡台词
        self.bubble_text = ""
        self.bubble_timer = 0.0
        self.bubble_duration = 3.2

        # 特效容器
        self.slashes: list[SlashArc] = []
        self.rings: list[ShockwaveRing] = []
        self.particles: list[Particle] = []
        self.floating_texts: list[FloatingText] = []
        self.afterimages: list[Afterimage] = []

        self._apply_window_size()
        self._place_initial()
        self._init_tray()

        self._last_tick = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        QTimer.singleShot(350, lambda: self.say_category("spawn", duration=4.7))

    # ---------------- 加载实机动画 ----------------

    def _load_anims(self) -> None:
        mf_path = ANIM_DIR / "manifest.json"
        if not mf_path.exists():
            raise FileNotFoundError(f"未找到实机动画清单：{mf_path}")
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        self.frame_size = int(mf.get("frame_size", 360))
        self.foot_ratio = float(mf.get("foot_y", 264)) / float(self.frame_size)

        for name, info in mf["anims"].items():
            strip_path = ANIM_DIR / info["file"]
            if not strip_path.exists():
                continue
            strip = QPixmap(str(strip_path))
            n = int(info["frames"])
            fs = self.frame_size
            left_frames = []
            right_frames = []
            for i in range(n):
                pm = strip.copy(i * fs, 0, fs, fs)
                left_frames.append(pm)
                right_frames.append(QPixmap.fromImage(pm.toImage().mirrored(True, False)))
            self.anims[name] = AnimClip(left_frames, right_frames, float(info["duration"]), bool(info["loop"]))

        if "idle1" not in self.anims:
            raise FileNotFoundError("缺少 idle1 实机动画！")

    def _draw_size(self) -> float:
        return self.pet_size * 2.02 * self.ult_scale

    def _apply_window_size(self) -> None:
        w = int(self.pet_size * 3.15)
        h = int(self.pet_size * 2.65)
        old_cx = self.x() + self.width() // 2
        old_by = self.y() + int(self.height() * 0.80)
        self.setFixedSize(w, h)
        if self.isVisible():
            self.move(old_cx - w // 2, old_by - int(h * 0.80))
            self._clamp_to_screen()

    def _anchor(self) -> tuple[float, float]:
        return self.width() * 0.52, self.height() * 0.80

    def _place_initial(self) -> None:
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else QRectF(0, 0, 1280, 720).toRect()
        x = geo.right() - self.width() + 24
        y = geo.bottom() - int(self.height() * 0.86)
        self.move(x, y)
        self._clamp_to_screen()

    def _clamp_to_screen(self) -> None:
        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        ax, ay = self._anchor()
        pad = self.pet_size * 0.42
        min_x = int(geo.left() - ax + pad)
        max_x = int(geo.right() - ax - pad)
        min_y = int(geo.top() - ay + self.pet_size * 0.72)
        max_y = int(geo.bottom() - ay + 6)
        nx = max(min_x, min(self.x(), max_x))
        ny = max(min_y, min(self.y(), max_y))
        if nx != self.x() or ny != self.y():
            self.move(nx, ny)

    def _init_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        if "renekton_circle_0" in self.icons:
            self.tray.setIcon(self.icons["renekton_circle_0"])
        elif "idle1" in self.anims:
            pm = self.anims["idle1"].frame_at(0.0, -1)
            self.tray.setIcon(QIcon(pm.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
        self.tray.setToolTip("荒漠屠夫 · 雷克顿桌宠（拖文件给我用 W 斩碎！）")
        tray_menu = QMenu()
        tray_menu.setStyleSheet(MENU_QSS)
        tray_menu.addAction("显示 / 召唤到右下角", self._summon_home)
        tray_menu.addAction(self.icons.get("skill_w", QIcon()), "选择文件用 W 摧毁...", self._choose_files_to_destroy)
        tray_menu.addAction(self.icons.get("skill_r", QIcon()), "触发 R 终极统治", self.do_r_ult)
        tray_menu.addSeparator()
        tray_menu.addAction("退出", self.quit_app)
        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(lambda reason: self._summon_home() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()

    def _summon_home(self) -> None:
        self.show()
        self.raise_()
        self._place_initial()
        self.say_category("w_ready", duration=2.6)

    def quit_app(self) -> None:
        self._timer.stop()
        self.tray.hide()
        self.close()
        QApplication.quit()

    # ---------------- 怒气与台词 ----------------

    def add_fury(self, amount: float) -> None:
        was_emp = self.fury >= 50.0
        self.fury = max(0.0, min(100.0, self.fury + amount))
        if self.fury >= 50.0 and not was_emp:
            self.audio.play_sfx("sfx_fury_ready")
            ax, ay = self._anchor()
            self.floating_texts.append(
                FloatingText(ax, ay - self.pet_size * 0.98, "红怒就绪！", QColor(255, 86, 56), size=14)
            )
            self._spawn_embers(ax, ay - self.pet_size * 0.45, 14, QColor(255, 78, 42))

    def say_clip(self, clip_id: str, duration: float = 3.2, play_audio: bool = True) -> None:
        entry = QUOTE_CLIPS.get(clip_id)
        if not entry:
            return
        text, _, _ = entry
        self.bubble_text = text
        self.bubble_duration = max(duration, 1.8 + len(text) * 0.11)
        self.bubble_timer = self.bubble_duration
        if play_audio:
            self.audio.play_voice(clip_id)

    def say_category(self, category: str, duration: float = 3.2, play_audio: bool = True) -> None:
        pool = CATEGORIES.get(category)
        if not pool:
            return
        self.say_clip(random.choice(pool), duration=duration, play_audio=play_audio)

    # ---------------- 技能与实机动作 ----------------

    def _wake_if_sleeping(self) -> None:
        if self.state == "sleep":
            self.state = "idle"
            self.cur_anim = "idle1"
            self.state_timer = 0.0
            self.say_category("wake", duration=2.4)

    def _play_emote(self, anim_name: str, quote_cat: str | None = None, duration_override: float | None = None) -> None:
        if self.state == "w_attack" or anim_name not in self.anims:
            return
        self._wake_if_sleeping()
        self.inactivity_s = 0.0
        self.state = "emote"
        self.cur_anim = anim_name
        self.state_timer = 0.0
        clip = self.anims[anim_name]
        self.state_duration = duration_override if duration_override is not None else min(clip.duration, 4.2)
        if quote_cat:
            self.say_category(quote_cat, duration=3.0)

    def do_q_spin(self) -> None:
        if self.state == "w_attack":
            return
        self._wake_if_sleeping()
        self.inactivity_s = 0.0
        self.state = "q_spin"
        self.cur_anim = "spell1_q"
        self.state_timer = 0.0
        self.state_duration = self.anims["spell1_q"].duration
        empowered = self.fury >= 50.0
        if empowered:
            self.fury -= 50.0
        self.add_fury(12.0 if not empowered else 0.0)
        self.audio.play_sfx("sfx_q_spin")
        self.say_category("q_spin", duration=2.6)

        ax, ay = self._anchor()
        cy = ay - self.pet_size * 0.36
        c_out = QColor(255, 65, 38) if empowered else QColor(88, 224, 132)
        c_core = QColor(255, 224, 138) if empowered else QColor(235, 255, 232)
        r = self.pet_size * (0.76 if empowered else 0.66) * self.ult_scale
        self.slashes.append(SlashArc(ax, cy, r, -20, 270, max_life=0.45, color_outer=c_out, color_core=c_core, thickness=20, ellipse_y=0.34))
        self.slashes.append(SlashArc(ax, cy + 6, r * 0.90, 150, 240, max_life=0.48, color_outer=c_out, color_core=c_core, thickness=15, reverse=True, ellipse_y=0.34))
        self.rings.append(ShockwaveRing(ax, ay - 6, r * 0.25, r * 1.15, c_out, max_life=0.42, width=4.5))
        for _ in range(7 if empowered else 4):
            self.particles.append(
                Particle(
                    ax + random.uniform(-42, 42),
                    cy + random.uniform(-10, 28),
                    random.uniform(-22, 22),
                    random.uniform(-90, -52),
                    random.uniform(9, 13),
                    QColor(92, 250, 128),
                    max_life=0.85,
                    gravity=-15,
                    kind="cross",
                )
            )
        heal_txt = "+120 生命" if empowered else "+45 生命"
        self.floating_texts.append(FloatingText(ax, cy - 46, heal_txt, QColor(102, 255, 138), size=13))

    def do_w_demo(self) -> None:
        if self.state == "w_attack":
            return
        self._start_w_sequence(target_path=None, demo=True)

    def do_e_dash(self) -> None:
        if self.state == "w_attack":
            return
        self._wake_if_sleeping()
        self.inactivity_s = 0.0
        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            cx = self.x() + self.width() / 2
            if cx - geo.left() < 220:
                self.facing = 1
            elif geo.right() - cx < 220:
                self.facing = -1
            else:
                self.facing = random.choice([-1, 1])
        self.state = "e_dash"
        self.cur_anim = "spell3_e"
        self.state_timer = 0.0
        self.state_duration = self.anims["spell3_e"].duration
        self.dash_vx = self.facing * 420.0
        self.dash_afterimage_t = 0.0
        self.add_fury(8.0)
        self.audio.play_sfx("sfx_e_dash")
        self.say_category("e_dash", duration=2.3)

        ax, ay = self._anchor()
        self._spawn_sand(ax, ay - 10, 16)

    def do_r_ult(self) -> None:
        if self.state == "w_attack":
            return
        self._wake_if_sleeping()
        self.inactivity_s = 0.0
        self.ult_remaining = 10.0
        self.state = "r_ult"
        self.cur_anim = "spell4_r"
        self.state_timer = 0.0
        self.state_duration = self.anims["spell4_r"].duration
        self._shake_amp = 9.0
        self.add_fury(25.0)
        self.audio.play_sfx("sfx_r_ult")
        self.say_category("r_ult", duration=3.2)

        ax, ay = self._anchor()
        self.rings.append(ShockwaveRing(ax, ay - 8, 22, self.pet_size * 0.95, QColor(255, 198, 66), max_life=0.55, width=7.0))
        self.rings.append(ShockwaveRing(ax, ay - 8, 12, self.pet_size * 0.72, QColor(255, 76, 42), max_life=0.45, width=5.0))
        self._spawn_embers(ax, ay - self.pet_size * 0.45, 28, QColor(255, 178, 52))
        self.floating_texts.append(FloatingText(ax, ay - self.pet_size * 1.12, "终极统治！", QColor(255, 212, 74), size=18))

    def do_attack(self) -> None:
        self._play_emote("attack1", "click")

    def do_taunt(self) -> None:
        self._play_emote("taunt", "taunt", duration_override=4.2)

    def do_joke(self) -> None:
        self._play_emote("joke", "joke", duration_override=4.0)

    def do_laugh(self) -> None:
        self._play_emote("laugh", "laugh", duration_override=3.8)

    def do_dance(self) -> None:
        self._play_emote("dance", None, duration_override=5.5)

    def toggle_sleep(self) -> None:
        if self.state == "w_attack":
            return
        if self.state == "sleep":
            self._wake_if_sleeping()
            self.inactivity_s = 0.0
        else:
            self.state = "sleep"
            self.cur_anim = "death_pose"
            self.state_timer = 0.0
            self.say_category("sleep", duration=3.2)

    # ---------------- 文件拖拽与 W 技能摧毁 ----------------

    def _choose_files_to_destroy(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "选择要交给雷克顿用 W 摧毁的文件")
        if files:
            self._handle_incoming_paths(files)

    def _handle_incoming_paths(self, paths: list[str]) -> None:
        valid = [os.path.abspath(p) for p in paths if os.path.exists(p)]
        if not valid:
            self.say_category("w_cancel", duration=2.4)
            return

        if self.confirm_delete or self.permanent_delete:
            dlg = ConfirmChopDialog(
                self,
                valid,
                permanent=self.permanent_delete,
                empowered=(self.fury >= 50.0),
            )
            center = self.geometry().center()
            dlg.adjustSize()
            dx = center.x() - dlg.width() // 2
            dy = max(40, center.y() - dlg.height() // 2 - 40)
            screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                dx = max(geo.left() + 12, min(dx, geo.right() - dlg.width() - 12))
                dy = max(geo.top() + 12, min(dy, geo.bottom() - dlg.height() - 12))
            dlg.move(dx, dy)
            accepted = dlg.exec() == QDialog.DialogCode.Accepted
            if accepted and dlg.skip_cb.isChecked() and not self.permanent_delete:
                self.confirm_delete = False
            if not accepted:
                self.say_category("w_cancel", duration=2.5)
                return

        self._destroy_queue.extend(valid)
        self._batch_total = len(self._destroy_queue)
        self._batch_ok = 0
        self._batch_fail = 0
        if self.state != "w_attack":
            self._pop_next_destroy()

    def _pop_next_destroy(self) -> None:
        if not self._destroy_queue:
            if self._batch_total > 1:
                if self._batch_ok > 0:
                    self.say_category("w_batch", duration=3.0)
                ax, ay = self._anchor()
                summary = f"已粉碎 {self._batch_ok}/{self._batch_total}"
                if self._batch_fail:
                    summary += f" (失败 {self._batch_fail})"
                self.floating_texts.append(FloatingText(ax, ay - self.pet_size * 1.05, summary, QColor(255, 224, 120), size=14))
            self._batch_total = 0
            return
        nxt = self._destroy_queue.popleft()
        self._start_w_sequence(target_path=nxt, demo=False)

    def _start_w_sequence(self, target_path: str | None, demo: bool) -> None:
        self._wake_if_sleeping()
        self.inactivity_s = 0.0
        self.state = "w_attack"
        self.state_timer = 0.0
        self._w_step = 0
        self._w_is_demo = demo
        self._w_pending_path = target_path
        self._pending_delete_result = None
        self._w_empowered = self.fury >= 50.0
        self._w_lunge_offset = 0.0

        if self._w_empowered:
            self.cur_anim = "spell2b_w_emp"
            self.state_duration = self.anims["spell2b_w_emp"].duration
            self.fury -= 50.0
            self.audio.play_sfx("sfx_w_empowered")
            self.say_category("w_empowered", duration=2.6)
        else:
            self.cur_anim = "spell2_w"
            self.state_duration = self.anims["spell2_w"].duration
            self.audio.play_sfx("sfx_w_slash")
            self.say_category("w_destroy" if not demo else "w_ready", duration=2.5)

        ax, ay = self._anchor()
        tx = ax + self.facing * (self.pet_size * 0.72)
        ty = ay - self.pet_size * 0.42
        if demo:
            dummy_pm = QPixmap(48, 48)
            dummy_pm.fill(Qt.GlobalColor.transparent)
            dp = QPainter(dummy_pm)
            dp.setRenderHint(QPainter.RenderHint.Antialiasing)
            dp.setBrush(QColor(235, 196, 108))
            dp.setPen(QColor(92, 58, 24))
            dp.drawRoundedRect(6, 4, 36, 40, 5, 5)
            dp.setPen(QColor(112, 34, 24))
            dp.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
            dp.drawText(dummy_pm.rect(), Qt.AlignmentFlag.AlignCenter, "靶")
            dp.end()
            self._target_card = TargetFileCard("训练假人", dummy_pm, tx, ty)
        else:
            assert target_path is not None
            finfo = QFileInfo(target_path)
            pm = self.icon_provider.icon(finfo).pixmap(48, 48)
            self._target_card = TargetFileCard(os.path.basename(target_path) or target_path, pm, tx, ty)

    def _trigger_w_hit(self, hit_idx: int) -> None:
        if not self._target_card:
            return
        tc = self._target_card
        emp = self._w_empowered
        is_final = (emp and hit_idx == 3) or (not emp and hit_idx == 2)

        self._w_lunge_offset = self.facing * (22.0 if is_final else 12.0)
        self._shake_amp = 10.5 if is_final else 5.5
        tc.flash = 1.0
        tc.shake = 12.0 if is_final else 7.0
        tc.cracks = min(2, hit_idx)
        self.audio.play_sfx("sfx_w_hit")

        c_out = QColor(255, 52, 36) if emp else QColor(246, 192, 62)
        c_core = QColor(255, 242, 188) if emp else QColor(255, 252, 232)
        base_ang = {1: -32.0, 2: 28.0, 3: -8.0}.get(hit_idx, 0.0)
        if self.facing > 0:
            base_ang = 180.0 - base_ang
        r = 66.0 if is_final else 54.0
        self.slashes.append(
            SlashArc(
                tc.x, tc.y, r, base_ang,
                165.0 if is_final else 135.0,
                max_life=0.28 if is_final else 0.22,
                color_outer=c_out, color_core=c_core,
                thickness=26.0 if is_final else 18.0,
                reverse=(hit_idx == 2),
            )
        )
        if is_final and emp:
            self.slashes.append(
                SlashArc(
                    tc.x, tc.y, r * 1.15, base_ang + 52, 155.0,
                    max_life=0.32,
                    color_outer=QColor(255, 168, 42), color_core=QColor(255, 250, 224),
                    thickness=20.0, reverse=True,
                )
            )

        self._spawn_embers(tc.x, tc.y, 18 if is_final else 9, c_out)
        self.rings.append(ShockwaveRing(tc.x, tc.y, 10, 68 if is_final else 44, c_out, max_life=0.30, width=4.5))

        # 伤害数字水平错开，避免连击重叠！
        dx_off = {1: -24.0, 2: 24.0, 3: 0.0}.get(hit_idx, 0.0)
        if is_final:
            dmg_text = f"斩杀 -{random.randint(480, 620)}!" if emp else f"-{random.randint(310, 390)}!"
            dmg_col = QColor(255, 92, 54) if emp else QColor(255, 222, 92)
            self.floating_texts.append(FloatingText(tc.x + dx_off, tc.y - 44, dmg_text, dmg_col, size=18))
        else:
            dmg_text = f"-{random.randint(180, 255)}"
            self.floating_texts.append(
                FloatingText(tc.x + dx_off, tc.y - 26, dmg_text, QColor(255, 240, 188), size=14)
            )

        if is_final:
            if not self._w_is_demo and self._w_pending_path:
                res = delete_path(self._w_pending_path, permanent=self.permanent_delete)
                self._pending_delete_result = res
                if res.ok:
                    self._batch_ok += 1
                    self._shatter_card(tc, emp)
                    self.audio.play_sfx("sfx_shred_pop")
                    self.add_fury(15.0 if not emp else 0.0)
                    tag = "已永久粉碎" if self.permanent_delete else "已移至回收站"
                    self.floating_texts.append(
                        FloatingText(tc.x, tc.y + 10, tag, QColor(120, 248, 152) if not self.permanent_delete else QColor(255, 118, 92), size=12, vy=-36)
                    )
                else:
                    self._batch_fail += 1
                    tc.visible = False
                    self.floating_texts.append(
                        FloatingText(tc.x, tc.y - 6, res.message, QColor(255, 108, 86), size=12, vy=-30, max_life=1.8)
                    )
            else:
                self._shatter_card(tc, emp)
                self.audio.play_sfx("sfx_shred_pop")
                self.add_fury(18.0 if not emp else 0.0)

    def _shatter_card(self, tc: TargetFileCard, emp: bool) -> None:
        tc.destroyed = True
        tc.visible = False
        colors = [
            QColor(246, 238, 220),
            QColor(228, 188, 98),
            QColor(255, 108, 68) if emp else QColor(156, 210, 235),
            QColor(200, 192, 178),
        ]
        for _ in range(26 if emp else 16):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(90, 270)
            self.particles.append(
                Particle(
                    tc.x + random.uniform(-16, 16),
                    tc.y + random.uniform(-16, 16),
                    math.cos(ang) * spd,
                    math.sin(ang) * spd - random.uniform(40, 130),
                    random.uniform(7, 13),
                    random.choice(colors),
                    max_life=random.uniform(0.55, 0.95),
                    gravity=360.0,
                    kind="shard",
                    angle=random.uniform(0, 360),
                    spin=random.uniform(-420, 420),
                )
            )

    def _spawn_embers(self, cx: float, cy: float, count: int, color: QColor) -> None:
        for _ in range(count):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(60, 210)
            self.particles.append(
                Particle(
                    cx, cy, math.cos(ang) * spd, math.sin(ang) * spd - 30,
                    random.uniform(5, 10),
                    color if random.random() < 0.7 else QColor(255, 240, 168),
                    max_life=random.uniform(0.30, 0.62), gravity=180.0,
                    kind="spark" if random.random() < 0.5 else "dot",
                    angle=math.degrees(ang),
                )
            )

    def _spawn_sand(self, cx: float, cy: float, count: int) -> None:
        for _ in range(count):
            self.particles.append(
                Particle(
                    cx + random.uniform(-24, 24), cy + random.uniform(-8, 6),
                    -self.facing * random.uniform(40, 130) + random.uniform(-20, 20),
                    random.uniform(-75, -18),
                    random.uniform(4, 9),
                    random.choice([QColor(214, 178, 108), QColor(186, 146, 82), QColor(240, 212, 148)]),
                    max_life=random.uniform(0.38, 0.72), gravity=120.0, kind="dot",
                )
            )

    # ---------------- 主循环 60 FPS ----------------

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now
        self.time_s += dt
        self.state_timer += dt

        if self.bubble_timer > 0:
            self.bubble_timer = max(0.0, self.bubble_timer - dt)

        if self.ult_remaining > 0:
            self.ult_remaining = max(0.0, self.ult_remaining - dt)
            self.add_fury(5.0 * dt)
            self.ult_scale += (1.28 - self.ult_scale) * min(1.0, dt * 8.0)
            if random.random() < 0.25:
                ax, ay = self._anchor()
                self._spawn_embers(ax + random.uniform(-50, 50), ay - random.uniform(10, self.pet_size * 0.7), 1, QColor(255, 184, 52))
        else:
            self.ult_scale += (1.0 - self.ult_scale) * min(1.0, dt * 6.0)

        self._shake_amp *= max(0.0, 1.0 - dt * 11.0)
        self._w_lunge_offset *= max(0.0, 1.0 - dt * 9.0)
        self._drag_tilt *= max(0.0, 1.0 - dt * 10.0)

        if self.state == "w_attack":
            self._update_w_attack(dt)
        elif self.state == "walk":
            self._update_walk(dt)
        elif self.state == "e_dash":
            self._update_dash(dt)
        elif self.state in ("q_spin", "r_ult", "emote"):
            if self.state_timer >= self.state_duration:
                self.state = "idle"
                self.cur_anim = "idle1"
                self.state_timer = 0.0
        elif self.state == "sleep":
            self.sleep_zzz_t += dt
            if self.sleep_zzz_t >= 1.15:
                self.sleep_zzz_t = 0.0
                ax, ay = self._anchor()
                self.particles.append(
                    Particle(
                        ax + self.facing * 20, ay - self.pet_size * 0.38,
                        random.uniform(8, 22), -38.0, random.uniform(11, 16),
                        QColor(246, 224, 152), max_life=1.7, gravity=-8.0, kind="zzz", text="Z",
                    )
                )
        elif self.state == "idle":
            self.inactivity_s += dt
            self.next_decision_s -= dt
            self.next_idle_quote_s -= dt
            if self.next_idle_quote_s <= 0:
                self.next_idle_quote_s = random.uniform(22.0, 38.0)
                self.say_category("idle", duration=3.4, play_audio=False)
            if self.inactivity_s >= 80.0:
                self.state = "sleep"
                self.cur_anim = "death_pose"
                self.state_timer = 0.0
                self.say_category("sleep", duration=3.0, play_audio=False)
            elif self.auto_patrol and self.next_decision_s <= 0:
                self.next_decision_s = random.uniform(5.0, 10.0)
                roll = random.random()
                if roll < 0.56:
                    self._start_walk()
                elif roll < 0.72:
                    self.do_taunt()
                elif roll < 0.86:
                    self.do_q_spin()
                else:
                    self.do_dance()

        self.slashes = [s for s in self.slashes if s.update(dt)]
        self.rings = [r for r in self.rings if r.update(dt)]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]
        self.afterimages = [a for a in self.afterimages if a.update(dt)]

        if self._target_card:
            tc = self._target_card
            tc.drop_progress = min(1.0, tc.drop_progress + dt * 5.8)
            tc.flash = max(0.0, tc.flash - dt * 5.2)
            tc.shake = max(0.0, tc.shake - dt * 32.0)
            tc.stun_angle += dt * 5.8

        self.update()

    def _start_walk(self) -> None:
        self.state = "walk"
        self.cur_anim = "run"
        self.state_timer = 0.0
        self.state_duration = random.uniform(2.2, 4.4)
        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            cx = self.x() + self.width() / 2
            if cx - geo.left() < 180:
                self.facing = 1
            elif geo.right() - cx < 180:
                self.facing = -1
            else:
                self.facing = random.choice([-1, 1])
        self.walk_vx = self.facing * random.uniform(62.0, 92.0)

    def _update_walk(self, dt: float) -> None:
        self.move(int(round(self.x() + self.walk_vx * dt)), self.y())
        old_x = self.x()
        self._clamp_to_screen()
        if self.x() != old_x:
            self.facing = -self.facing
            self.walk_vx = -self.walk_vx
        if self.state_timer >= self.state_duration:
            self.state = "idle"
            self.cur_anim = "idle1"
            self.state_timer = 0.0

    def _update_dash(self, dt: float) -> None:
        self.dash_afterimage_t += dt
        if self.dash_afterimage_t >= 0.05:
            self.dash_afterimage_t = 0.0
            ax, ay = self._anchor()
            ds = self._draw_size()
            pm = self._current_frame()
            self.afterimages.append(
                Afterimage(pm, ax - ds / 2.0, ay - ds * self.foot_ratio, ds, ds, max_life=0.26)
            )
            self._spawn_sand(ax, ay - 6, 3)

        self.move(int(round(self.x() + self.dash_vx * dt)), self.y())
        self._clamp_to_screen()
        self.dash_vx *= max(0.0, 1.0 - dt * 2.2)
        if self.state_timer >= self.state_duration:
            self.state = "idle"
            self.cur_anim = "idle1"
            self.state_timer = 0.0

    def _update_w_attack(self, dt: float) -> None:
        t = self.state_timer
        # 与真实 Riot Spell2 / Spell2b 挥刀节奏同步触发！
        if self._w_empowered:
            if self._w_step == 0 and t >= 0.24:
                self._w_step = 1; self._trigger_w_hit(1)
            elif self._w_step == 1 and t >= 0.48:
                self._w_step = 2; self._trigger_w_hit(2)
            elif self._w_step == 2 and t >= 0.74:
                self._w_step = 3; self._trigger_w_hit(3)
        else:
            if self._w_step == 0 and t >= 0.26:
                self._w_step = 1; self._trigger_w_hit(1)
            elif self._w_step == 1 and t >= 0.56:
                self._w_step = 2; self._trigger_w_hit(2)

        if t >= self.state_duration:
            self._target_card = None
            self.state = "idle"
            self.cur_anim = "idle1"
            self.state_timer = 0.0
            if self._destroy_queue:
                QTimer.singleShot(80, self._pop_next_destroy)

    # ---------------- 渲染 ----------------

    def _current_frame(self) -> QPixmap:
        clip = self.anims.get(self.cur_anim) or self.anims["idle1"]
        t = self.time_s if clip.loop else self.state_timer
        return clip.frame_at(t, self.facing)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        ax, ay = self._anchor()
        sx = random.uniform(-self._shake_amp, self._shake_amp) if self._shake_amp > 0.3 else 0.0
        sy = random.uniform(-self._shake_amp, self._shake_amp) if self._shake_amp > 0.3 else 0.0
        ax += sx + self._w_lunge_offset
        ay += sy

        ds = self._draw_size()
        size = self.pet_size * self.ult_scale

        for ai in self.afterimages:
            ai.draw(p)

        if self._drop_hover:
            draw_drop_zone(p, ax, ay - size * 0.45, size * 0.58, self.fury >= 50.0, self.time_s)

        if self.ult_remaining > 0:
            draw_ult_aura(p, ax, ay - size * 0.44, size * 0.60, self.time_s)

        if self.state != "drag":
            shadow_grad = QRadialGradient(ax, ay - 6, size * 0.42)
            shadow_grad.setColorAt(0.0, QColor(12, 8, 4, 130))
            shadow_grad.setColorAt(1.0, QColor(12, 8, 4, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(shadow_grad)
            p.drawEllipse(QPointF(ax, ay - 6), size * 0.42, size * 0.11)

        rot_deg = 0.0
        scale_x, scale_y = 1.0, 1.0
        if self.state == "sleep":
            b = math.sin(self.time_s * 1.9)
            scale_x = 1.0 + b * 0.024
            scale_y = 1.0 - b * 0.022
        elif self.state == "drag":
            rot_deg = self._drag_tilt

        pm = self._current_frame()
        p.save()
        p.translate(ax, ay)
        p.rotate(rot_deg)
        p.scale(scale_x, scale_y)
        p.drawPixmap(QRectF(-ds / 2.0, -ds * self.foot_ratio, ds, ds).toRect(), pm)
        p.restore()

        if self.state == "w_attack" and self._target_card:
            self._target_card.draw(p, self._w_empowered)

        for ring in self.rings:
            ring.draw(p)
        for sl in self.slashes:
            sl.draw(p)
        for pt in self.particles:
            pt.draw(p)

        bar_ax, bar_ay = self._anchor()
        draw_fury_bar(
            p, bar_ax, bar_ay + 4.0,
            width=max(108.0, self.pet_size * 0.68),
            fury=self.fury,
            ult_active=(self.ult_remaining > 0),
            time_s=self.time_s,
        )

        for ft in self.floating_texts:
            ft.draw(p)

        if self.bubble_timer > 0 and self.bubble_text:
            if self.bubble_timer < 0.42:
                op = self.bubble_timer / 0.42
            elif self.bubble_duration - self.bubble_timer < 0.08:
                op = (self.bubble_duration - self.bubble_timer) / 0.08
            else:
                op = 1.0
            draw_speech_bubble(
                p, bar_ax, ay - size * 0.86,
                max_w=self.width() - 24,
                text=self.bubble_text,
                opacity=op,
            )

        p.end()

    # ---------------- 鼠标与文件拖放 ----------------

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_moved = False
            self._drag_press_global = event.globalPosition().toPoint()
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._drag_last_x = event.globalPosition().toPoint().x()
            self.inactivity_s = 0.0
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            gp = event.globalPosition().toPoint()
            if not self._drag_moved and (gp - self._drag_press_global).manhattanLength() > 6:
                self._drag_moved = True
                if self.state != "w_attack":
                    self.state = "drag"
                    self.cur_anim = "drag_pose"
                    self.audio.play_sfx("sfx_drag")
                    self.say_category("drag", duration=2.4)
            if self._drag_moved:
                dx = gp.x() - self._drag_last_x
                self._drag_last_x = gp.x()
                self._drag_tilt = max(-22.0, min(22.0, dx * 1.4))
                self.move(gp - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            if self._drag_moved:
                if self.state == "drag":
                    self.state = "idle"
                    self.cur_anim = "idle1"
                    self.state_timer = 0.0
                self._clamp_to_screen()
            else:
                if self.state == "sleep":
                    self._wake_if_sleeping()
                elif self.state != "w_attack":
                    self.add_fury(6.0)
                    self._play_emote("attack1", "click", duration_override=0.9)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.state != "w_attack":
            random.choice([self.do_q_spin, self.do_w_demo, self.do_e_dash, self.do_r_ult])()
            event.accept()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        md: QMimeData = event.mimeData()
        if md.hasUrls() and any(u.isLocalFile() for u in md.urls()):
            self._drop_hover = True
            self.say_category("w_hover", duration=2.5, play_audio=False)
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802
        if self._drop_hover:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:  # noqa: N802
        self._drop_hover = False
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._drop_hover = False
        md: QMimeData = event.mimeData()
        if md.hasUrls():
            paths = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
            if paths:
                event.acceptProposedAction()
                QTimer.singleShot(20, lambda: self._handle_incoming_paths(paths))
                return
        event.ignore()

    # ---------------- 右键菜单 ----------------

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(MENU_QSS)

        act_menu = menu.addMenu("⚔️ 技能与实机动作")
        act_menu.addAction(self.icons.get("skill_q", QIcon()), "Q - 巨鳄狂袭（实机旋风斩）", self.do_q_spin)
        act_menu.addAction(self.icons.get("skill_w", QIcon()), "W - 冷酷捕猎（演练斩击）", self.do_w_demo)
        act_menu.addAction(self.icons.get("skill_e", QIcon()), "E - 横冲直撞（实机突进）", self.do_e_dash)
        act_menu.addAction(self.icons.get("skill_r", QIcon()), "R - 终极统治（变大咆哮！）", self.do_r_ult)
        act_menu.addSeparator()
        act_menu.addAction("普通攻击（Attack1）", self.do_attack)
        act_menu.addAction("嘲讽（Ctrl+2）", self.do_taunt)
        act_menu.addAction("跳舞（Ctrl+3）", self.do_dance)
        act_menu.addAction("大笑（Ctrl+4）", self.do_laugh)
        act_menu.addAction("讲笑话（Ctrl+1）", self.do_joke)
        act_menu.addAction("唤醒" if self.state == "sleep" else "躺下睡觉", self.toggle_sleep)

        file_menu = menu.addMenu(self.icons.get("skill_w", QIcon()), "文件摧毁设置")
        file_menu.addAction(self.icons.get("skill_w", QIcon()), "选择文件用 W 摧毁...", self._choose_files_to_destroy)
        file_menu.addSeparator()
        mode_group = QActionGroup(file_menu)
        a_rec = QAction("安全模式：移至回收站（推荐）", file_menu, checkable=True, checked=not self.permanent_delete)
        a_perm = QAction("危险模式：永久粉碎（不可恢复）", file_menu, checkable=True, checked=self.permanent_delete)
        mode_group.addAction(a_rec)
        mode_group.addAction(a_perm)
        a_rec.triggered.connect(lambda: setattr(self, "permanent_delete", False))
        a_perm.triggered.connect(lambda: setattr(self, "permanent_delete", True))
        file_menu.addAction(a_rec)
        file_menu.addAction(a_perm)

        a_conf = QAction("摧毁前弹出确认框", file_menu, checkable=True, checked=self.confirm_delete)
        a_conf.triggered.connect(lambda checked: setattr(self, "confirm_delete", checked))
        file_menu.addAction(a_conf)

        menu.addSeparator()
        menu.addAction(self.icons.get("skill_p", QIcon()), "一键拉满红怒 (100)", lambda: self.add_fury(100.0))

        asset_menu = menu.addMenu("📦 资源与导入")
        asset_menu.addAction("打开本地资源安装向导...", self._open_setup_wizard)
        asset_menu.addAction("导入自定义 .glb 模型并烘焙...", self._import_glb_model)
        asset_menu.addAction("生成离线音效 / 默认语音", self._gen_default_audio)
        asset_menu.addSeparator()
        asset_menu.addAction("打开本地资源目录 (assets/)", self._open_assets_dir)

        size_menu = menu.addMenu("📏 桌宠大小")
        sg = QActionGroup(size_menu)
        for label, px in (("小 (135px)", 135), ("中 (175px)", 175), ("大 (220px)", 220)):
            a = QAction(label, size_menu, checkable=True, checked=(self.pet_size == px))
            sg.addAction(a)
            a.triggered.connect(lambda _=False, s=px: self._set_pet_size(s))
            size_menu.addAction(a)

        a_patrol = QAction("自动巡逻漫步", menu, checkable=True, checked=self.auto_patrol)
        a_patrol.triggered.connect(lambda c: setattr(self, "auto_patrol", c))
        menu.addAction(a_patrol)

        a_top = QAction("始终置顶", menu, checkable=True, checked=self.always_on_top)
        a_top.triggered.connect(self._toggle_on_top)
        menu.addAction(a_top)

        a_audio = QAction("语音与音效", menu, checkable=True, checked=self.audio.enabled)
        a_audio.triggered.connect(lambda c: setattr(self.audio, "enabled", c))
        menu.addAction(a_audio)

        vol_wrap = QWidget()
        vol_lay = QHBoxLayout(vol_wrap)
        vol_lay.setContentsMargins(14, 4, 14, 6)
        lbl = QLabel("音量")
        lbl.setStyleSheet("color: #f6e7c3; font-family: 'Microsoft YaHei'; font-size: 12px;")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(int(self.audio.volume * 100))
        slider.setFixedWidth(120)
        slider.valueChanged.connect(lambda v: self.audio.set_volume(v / 100.0))
        vol_lay.addWidget(lbl)
        vol_lay.addWidget(slider)
        wa = QWidgetAction(menu)
        wa.setDefaultWidget(vol_wrap)
        menu.addAction(wa)

        menu.addSeparator()
        menu.addAction("退出雷克顿", self.quit_app)
        menu.exec(global_pos)

    def _set_pet_size(self, px: int) -> None:
        self.pet_size = px
        self._apply_window_size()

    def _open_assets_dir(self) -> None:
        d = BASE_DIR / "assets"
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(str(d))

    def _reload_anims_safe(self) -> None:
        self.anims.clear()
        self._load_anims()
        self.state = "idle"
        self.cur_anim = "idle1"
        self.state_timer = 0.0
        self.update()

    def _import_glb_model(self) -> None:
        if self._busy_task:
            QMessageBox.information(self, "请稍候", "正在后台处理资源任务，请稍后再试。")
            return
        fp, _ = QFileDialog.getOpenFileName(self, "选择 glTF 2.0 骨骼动画模型 (.glb)", "", "GLB Model (*.glb)")
        if not fp:
            return
        self._busy_task = True
        self.bubble_text = "正在本地烘焙 3D 动画，请稍候（约 1 分钟）……"
        self.bubble_duration = 12.0
        self.bubble_timer = 12.0

        def worker() -> None:
            ok, msg = True, ""
            try:
                dst = BASE_DIR / "assets" / "official" / "renekton.glb"
                dst.parent.mkdir(parents=True, exist_ok=True)
                if Path(fp).resolve() != dst.resolve():
                    shutil.copy2(fp, dst)
                res = subprocess.run([sys.executable, str(BASE_DIR / "bake_glb_animations.py")], capture_output=True, text=True)
                if res.returncode != 0:
                    ok, msg = False, (res.stderr or res.stdout or "烘焙失败")[-400:]
            except Exception as exc:
                ok, msg = False, str(exc)

            def done() -> None:
                self._busy_task = False
                if ok:
                    self._reload_anims_safe()
                    self.bubble_text = "动画模型导入并烘焙完成！"
                    self.bubble_duration = 3.5
                    self.bubble_timer = 3.5
                else:
                    QMessageBox.warning(self, "导入失败", msg)

            QTimer.singleShot(0, self, done)

        threading.Thread(target=worker, daemon=True).start()

    def _gen_default_audio(self) -> None:
        if self._busy_task:
            return
        self._busy_task = True
        self.bubble_text = "正在生成离线音效与默认语音……"
        self.bubble_duration = 8.0
        self.bubble_timer = 8.0

        def worker() -> None:
            try:
                import setup_assets
                setup_assets.ensure_audio_fallback(with_tts=True)
            except Exception:
                pass

            def done() -> None:
                self._busy_task = False
                self.audio = RenektonAudio(self)
                self.bubble_text = "音效与默认语音已就绪！"
                self.bubble_duration = 3.0
                self.bubble_timer = 3.0

            QTimer.singleShot(0, self, done)

        threading.Thread(target=worker, daemon=True).start()

    def _open_setup_wizard(self) -> None:
        from setup_wizard import SetupWizardDialog
        dlg = SetupWizardDialog(self)
        dlg.exec()
        import setup_assets
        if setup_assets.has_real_anims():
            self._reload_anims_safe()
        self.audio = RenektonAudio(self)
        for key in ("skill_p", "skill_q", "skill_w", "skill_e", "skill_r", "renekton_circle_0"):
            ip = ICON_DIR / f"{key}.png"
            if ip.exists():
                self.icons[key] = QIcon(str(ip))
        if "renekton_circle_0" in self.icons:
            self.tray.setIcon(self.icons["renekton_circle_0"])

    def _toggle_on_top(self, checked: bool) -> None:
        self.always_on_top = checked
        pos = self.pos()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, checked)
        self.show()
        self.move(pos)
