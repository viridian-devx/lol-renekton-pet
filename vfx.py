# -*- coding: utf-8 -*-
"""雷克顿桌宠 60 FPS QPainter 特效系统：刀光、红怒粒子、碎纸屑、伤害数字、眩晕星环、文件砧板卡片。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)


@dataclass
class SlashArc:
    cx: float
    cy: float
    radius: float
    angle_deg: float       # 中心角度
    sweep_deg: float       # 弧度跨度
    life: float = 0.0
    max_life: float = 0.24
    color_outer: QColor = field(default_factory=lambda: QColor(255, 196, 54))
    color_core: QColor = field(default_factory=lambda: QColor(255, 250, 220))
    thickness: float = 20.0
    reverse: bool = False
    ellipse_y: float = 1.0

    def update(self, dt: float) -> bool:
        self.life += dt
        return self.life < self.max_life

    def draw(self, p: QPainter) -> None:
        t = min(1.0, self.life / self.max_life)
        alpha = max(0.0, 1.0 - t * t)
        p.save()
        p.translate(self.cx, self.cy)
        if self.ellipse_y != 1.0:
            p.scale(1.0, self.ellipse_y)
        p.rotate(self.angle_deg)
        if self.reverse:
            p.scale(1.0, -1.0)

        # 绘制月牙形尖锐刀光
        steps = 18
        start_a = -self.sweep_deg * 0.5 + t * 28.0
        cur_sweep = self.sweep_deg * (0.9 + 0.15 * t)
        outer_pts = []
        inner_pts = []
        for i in range(steps + 1):
            u = i / steps
            ang = math.radians(start_a + u * cur_sweep)
            w = math.sin(u * math.pi) ** 0.75 * self.thickness * (1.0 - 0.55 * t)
            r_out = self.radius + w * 0.55
            r_in = max(4.0, self.radius - w * 0.75)
            outer_pts.append(QPointF(math.cos(ang) * r_out, math.sin(ang) * r_out))
            inner_pts.append(QPointF(math.cos(ang) * r_in, math.sin(ang) * r_in))

        path = QPainterPath()
        path.moveTo(outer_pts[0])
        for pt in outer_pts[1:]:
            path.lineTo(pt)
        for pt in reversed(inner_pts):
            path.lineTo(pt)
        path.closeSubpath()

        c_out = QColor(self.color_outer)
        c_out.setAlphaF(alpha * 0.55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c_out)
        p.drawPath(path)

        # 更亮更细的内刃高光
        c_core = QColor(self.color_core)
        c_core.setAlphaF(alpha * 0.95)
        p.scale(0.96, 0.96)
        p.setBrush(c_core)
        p.drawPath(path)
        p.restore()


@dataclass
class ShockwaveRing:
    cx: float
    cy: float
    r_start: float
    r_end: float
    color: QColor
    life: float = 0.0
    max_life: float = 0.34
    width: float = 5.0

    def update(self, dt: float) -> bool:
        self.life += dt
        return self.life < self.max_life

    def draw(self, p: QPainter) -> None:
        t = min(1.0, self.life / self.max_life)
        ease = 1.0 - (1.0 - t) ** 3
        r = self.r_start + (self.r_end - self.r_start) * ease
        c = QColor(self.color)
        c.setAlphaF(max(0.0, (1.0 - t) * 0.85))
        p.save()
        pen = QPen(c, max(1.0, self.width * (1.0 - t * 0.7)))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(self.cx, self.cy), r, r * 0.65)
        p.restore()


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    size: float
    color: QColor
    life: float = 0.0
    max_life: float = 0.6
    gravity: float = 280.0
    kind: str = "dot"  # "dot" | "shard" | "spark" | "cross" | "zzz" | "sand"
    angle: float = 0.0
    spin: float = 0.0
    text: str = ""

    def update(self, dt: float) -> bool:
        self.life += dt
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt
        if self.kind == "dot" or self.kind == "spark":
            self.vx *= 0.97
        return self.life < self.max_life

    def draw(self, p: QPainter) -> None:
        t = min(1.0, self.life / self.max_life)
        alpha = max(0.0, 1.0 - t ** 1.4)
        c = QColor(self.color)
        c.setAlphaF(alpha)
        p.save()
        p.translate(self.x, self.y)
        p.rotate(self.angle)

        if self.kind == "shard":
            # 撕裂的文件纸屑
            p.setPen(QPen(QColor(80, 60, 40, int(alpha * 180)), 0.8))
            p.setBrush(c)
            s = self.size
            path = QPainterPath()
            path.moveTo(-s * 0.6, -s * 0.4)
            path.lineTo(s * 0.7, -s * 0.25)
            path.lineTo(s * 0.45, s * 0.5)
            path.lineTo(-s * 0.5, s * 0.35)
            path.closeSubpath()
            p.drawPath(path)
        elif self.kind == "spark":
            p.setPen(QPen(c, max(1.2, self.size * 0.35), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(-self.size, 0), QPointF(self.size, 0))
        elif self.kind == "cross":
            # Q 技能治疗十字
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            s = self.size
            p.drawRect(QRectF(-s * 0.22, -s * 0.7, s * 0.44, s * 1.4))
            p.drawRect(QRectF(-s * 0.7, -s * 0.22, s * 1.4, s * 0.44))
        elif self.kind == "zzz":
            font = QFont("Microsoft YaHei", int(max(8, self.size)), QFont.Weight.Bold)
            p.setFont(font)
            p.setPen(QPen(QColor(25, 22, 18, int(alpha * 220)), 2.5))
            p.drawText(QPointF(-8, 4), self.text or "Z")
            p.setPen(c)
            p.drawText(QPointF(-8, 4), self.text or "Z")
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(0, 0), self.size * 0.5, self.size * 0.5)
        p.restore()


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: QColor
    size: int = 16
    vy: float = -58.0
    life: float = 0.0
    max_life: float = 0.95
    bold: bool = True

    def update(self, dt: float) -> bool:
        self.life += dt
        self.y += self.vy * dt
        self.vy *= 0.93
        return self.life < self.max_life

    def draw(self, p: QPainter) -> None:
        t = min(1.0, self.life / self.max_life)
        # 前段弹跳放大
        scale = 1.0 + 0.35 * math.exp(-t * 14.0) * math.sin(min(t * 25.0, math.pi))
        alpha = 1.0 if t < 0.6 else max(0.0, (1.0 - t) / 0.4)
        p.save()
        p.translate(self.x, self.y)
        p.scale(scale, scale)
        font = QFont("Microsoft YaHei", self.size, QFont.Weight.Black if self.bold else QFont.Weight.Bold)
        p.setFont(font)
        fm = QFontMetrics(font)
        w = fm.horizontalAdvance(self.text)
        h = fm.height()
        path = QPainterPath()
        path.addText(QPointF(-w / 2.0, h * 0.25), font, self.text)

        outline = QColor(18, 12, 8, int(alpha * 245))
        p.setPen(QPen(outline, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        fill = QColor(self.color)
        fill.setAlphaF(alpha)
        p.fillPath(path, fill)
        p.restore()


@dataclass
class TargetFileCard:
    name: str
    icon: QPixmap
    x: float
    y: float
    cracks: int = 0
    flash: float = 0.0
    shake: float = 0.0
    stun_angle: float = 0.0
    visible: bool = True
    destroyed: bool = False
    drop_progress: float = 0.0

    def draw(self, p: QPainter, empowered: bool) -> None:
        if not self.visible or self.destroyed:
            return
        rng_x = random.uniform(-self.shake, self.shake) if self.shake > 0.2 else 0.0
        rng_y = random.uniform(-self.shake, self.shake) if self.shake > 0.2 else 0.0
        cx = self.x + rng_x
        cy = self.y + rng_y - (1.0 - self.drop_progress) * 75.0

        p.save()
        p.translate(cx, cy)

        # 砧板发光阴影底座
        glow_col = QColor(235, 55, 45, 95) if empowered else QColor(245, 190, 70, 85)
        grad = QRadialGradient(0, 22, 38)
        grad.setColorAt(0.0, glow_col)
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QPointF(0, 22), 40, 14)

        # 卡片底框
        card_rect = QRectF(-34, -34, 68, 68)
        border_col = QColor(255, 78, 52) if empowered else QColor(224, 178, 88)
        p.setPen(QPen(border_col, 2.4))
        bg = QColor(36, 26, 20, 228)
        if self.flash > 0.05:
            f = min(1.0, self.flash)
            bg = QColor(
                int(36 + 219 * f),
                int(26 + 229 * f),
                int(20 + 235 * f),
                240,
            )
        p.setBrush(bg)
        p.drawRoundedRect(card_rect, 10, 10)

        # 图标
        if not self.icon.isNull():
            icon_rect = QRectF(-20, -25, 40, 40)
            p.drawPixmap(icon_rect.toRect(), self.icon)

        # 文件名
        font = QFont("Microsoft YaHei", 7, QFont.Weight.Bold)
        p.setFont(font)
        fm = QFontMetrics(font)
        short = fm.elidedText(self.name, Qt.TextElideMode.ElideMiddle, 60)
        p.setPen(QColor(255, 244, 214) if self.flash < 0.5 else QColor(40, 25, 18))
        p.drawText(QRectF(-31, 16, 62, 16), Qt.AlignmentFlag.AlignCenter, short)

        # 裂纹效果 (随连击加深)
        if self.cracks >= 1:
            p.setPen(QPen(QColor(255, 95, 55) if empowered else QColor(255, 245, 200), 2.2))
            p.drawLine(QPointF(-24, -18), QPointF(8, 2))
            p.drawLine(QPointF(8, 2), QPointF(26, 18))
        if self.cracks >= 2:
            p.setPen(QPen(QColor(255, 230, 160), 2.4))
            p.drawLine(QPointF(22, -22), QPointF(-4, 4))
            p.drawLine(QPointF(-4, 4), QPointF(-22, 22))
            p.drawLine(QPointF(-10, -2), QPointF(-26, -4))

        # 眩晕星环 (W技能经典眩晕特效!)
        for i in range(3):
            ang = self.stun_angle + i * (2.0 * math.pi / 3.0)
            sx = math.cos(ang) * 24.0
            sy = -42.0 + math.sin(ang) * 6.5
            p.save()
            p.translate(sx, sy)
            p.rotate(math.degrees(ang) * 1.5)
            star = QPainterPath()
            for k in range(8):
                ra = k * math.pi / 4.0
                rr = 6.0 if k % 2 == 0 else 2.5
                pt = QPointF(math.cos(ra) * rr, math.sin(ra) * rr)
                if k == 0:
                    star.moveTo(pt)
                else:
                    star.lineTo(pt)
            star.closeSubpath()
            p.setPen(QPen(QColor(120, 68, 12), 1.0))
            p.setBrush(QColor(255, 224, 72))
            p.drawPath(star)
            p.restore()

        p.restore()


@dataclass
class Afterimage:
    pixmap: QPixmap
    x: float
    y: float
    w: float
    h: float
    life: float = 0.0
    max_life: float = 0.28

    def update(self, dt: float) -> bool:
        self.life += dt
        return self.life < self.max_life

    def draw(self, p: QPainter) -> None:
        alpha = max(0.0, (1.0 - self.life / self.max_life) * 0.42)
        p.save()
        p.setOpacity(alpha)
        p.drawPixmap(QRectF(self.x, self.y, self.w, self.h).toRect(), self.pixmap)
        p.restore()


def draw_fury_bar(p: QPainter, cx: float, cy: float, width: float, fury: float, ult_active: bool, time_s: float) -> None:
    """绘制 LOL 风格雷克顿怒气条（≥50 变为强化红怒！）。"""
    empowered = fury >= 50.0
    h = 9.0
    x = cx - width / 2.0
    y = cy

    p.save()
    # 背景外发光 (红怒 / 大招期间)
    if empowered or ult_active:
        pulse = 0.55 + 0.45 * math.sin(time_s * 9.0)
        glow = QColor(255, 58, 36, int(115 * pulse))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawRoundedRect(QRectF(x - 3, y - 3, width + 6, h + 6), 6, 6)

    # 底槽
    p.setPen(QPen(QColor(186, 146, 72, 235), 1.4))
    p.setBrush(QColor(24, 18, 14, 225))
    p.drawRoundedRect(QRectF(x, y, width, h), 4, 4)

    # 填充条
    ratio = max(0.0, min(1.0, fury / 100.0))
    fill_w = max(0.0, (width - 2.0) * ratio)
    if fill_w > 0.5:
        grad = QLinearGradient(x, y, x + width, y)
        if empowered:
            grad.setColorAt(0.0, QColor(220, 32, 28))
            grad.setColorAt(0.65, QColor(255, 72, 42))
            grad.setColorAt(1.0, QColor(255, 210, 92))
        else:
            grad.setColorAt(0.0, QColor(178, 152, 118))
            grad.setColorAt(1.0, QColor(238, 224, 198))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(x + 1, y + 1, fill_w, h - 2), 3, 3)

    # 50 怒气强化刻度线
    mid_x = x + width * 0.5
    p.setPen(QPen(QColor(255, 240, 200, 220), 1.3))
    p.drawLine(QPointF(mid_x, y + 0.5), QPointF(mid_x, y + h - 0.5))

    # 数值小字
    font = QFont("Microsoft YaHei", 7, QFont.Weight.Bold)
    p.setFont(font)
    label = f"红怒 {int(fury)}" if empowered else f"怒气 {int(fury)}"
    p.setPen(QColor(255, 110, 82) if empowered else QColor(235, 220, 185))
    p.drawText(QRectF(x - 10, y + h + 1, width + 20, 14), Qt.AlignmentFlag.AlignCenter, label)
    p.restore()


def draw_speech_bubble(p: QPainter, cx: float, bottom_y: float, max_w: float, text: str, opacity: float) -> None:
    """绘制恕瑞玛青铜暗金风格台词气泡。"""
    if not text or opacity <= 0.02:
        return
    p.save()
    p.setOpacity(max(0.0, min(1.0, opacity)))

    font = QFont("Microsoft YaHei", 10, QFont.Weight.Bold)
    p.setFont(font)
    fm = QFontMetrics(font)

    inner_max = max(120, int(max_w - 26))
    text_rect = fm.boundingRect(0, 0, inner_max, 200, Qt.TextFlag.TextWordWrap, text)
    bw = max(92.0, text_rect.width() + 26.0)
    bh = max(34.0, text_rect.height() + 18.0)

    bx = max(8.0, min(cx - bw / 2.0, p.device().width() - bw - 8.0))
    by = max(6.0, bottom_y - bh - 10.0)

    # 气泡主体路径 + 指向鳄鱼的小三角
    bubble = QPainterPath()
    bubble.addRoundedRect(QRectF(bx, by, bw, bh), 11, 11)
    tail_x = max(bx + 18, min(cx, bx + bw - 18))
    tail = QPainterPath()
    tail.moveTo(tail_x - 7, by + bh - 1)
    tail.lineTo(tail_x, by + bh + 9)
    tail.lineTo(tail_x + 7, by + bh - 1)
    tail.closeSubpath()
    merged = bubble.united(tail)

    # 柔和暗阴影
    p.save()
    p.translate(0, 3)
    p.fillPath(merged, QColor(0, 0, 0, 95))
    p.restore()

    # 暗曜石底 + 恕瑞玛金边
    grad = QLinearGradient(bx, by, bx, by + bh)
    grad.setColorAt(0.0, QColor(42, 32, 24, 242))
    grad.setColorAt(1.0, QColor(24, 18, 14, 242))
    p.setBrush(grad)
    p.setPen(QPen(QColor(224, 178, 86, 240), 2.0))
    p.drawPath(merged)

    # 文本
    p.setPen(QColor(255, 242, 206))
    p.drawText(
        QRectF(bx + 13, by + 9, bw - 26, bh - 18),
        Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
        text,
    )
    p.restore()


def draw_ult_aura(p: QPainter, cx: float, cy: float, radius: float, time_s: float) -> None:
    """绘制 R 技能「终极统治」暗金沙暴旋涡与电弧。"""
    p.save()
    # 脚下暗金沙暴光环
    grad = QRadialGradient(cx, cy + radius * 0.55, radius * 1.15)
    grad.setColorAt(0.0, QColor(255, 168, 42, 115))
    grad.setColorAt(0.45, QColor(186, 52, 24, 70))
    grad.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawEllipse(QPointF(cx, cy + radius * 0.55), radius * 1.15, radius * 0.36)

    # 旋转沙暴环
    for ring in range(2):
        r_x = radius * (0.76 + ring * 0.24)
        r_y = r_x * 0.28
        base_deg = (time_s * (180 if ring == 0 else -135) + ring * 90) % 360
        pen = QPen(QColor(255, 206, 78, 175) if ring == 0 else QColor(255, 86, 48, 155), 3.2 - ring * 0.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        rect = QRectF(cx - r_x, cy + radius * 0.50 - r_y, r_x * 2, r_y * 2)
        p.drawArc(rect, int(base_deg * 16), int(125 * 16))
        p.drawArc(rect, int((base_deg + 180) * 16), int(115 * 16))

    # 身体周围偶发闪电弧
    if int(time_s * 12) % 2 == 0:
        seed = int(time_s * 16)
        rng = random.Random(seed)
        for _ in range(2):
            ang = rng.uniform(0, 2 * math.pi)
            p1 = QPointF(cx + math.cos(ang) * radius * 0.52, cy + math.sin(ang) * radius * 0.55)
            pm = QPointF(
                p1.x() + rng.uniform(-16, 16),
                p1.y() - rng.uniform(10, 28),
            )
            p2 = QPointF(
                pm.x() + rng.uniform(-18, 18),
                pm.y() - rng.uniform(8, 22),
            )
            p.setPen(QPen(QColor(255, 236, 130, 220), 2.0))
            p.drawLine(p1, pm)
            p.drawLine(pm, p2)
    p.restore()


def draw_drop_zone(p: QPainter, cx: float, cy: float, radius: float, empowered: bool, time_s: float) -> None:
    """当用户拖着文件悬停到雷克顿身上时显示的砧板准星光环。"""
    p.save()
    pulse = 1.0 + 0.08 * math.sin(time_s * 10.0)
    r = radius * pulse
    col = QColor(255, 72, 48, 220) if empowered else QColor(255, 198, 72, 220)

    fill = QRadialGradient(cx, cy, r)
    fill.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), 40))
    fill.setColorAt(0.85, QColor(col.red(), col.green(), col.blue(), 70))
    fill.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawEllipse(QPointF(cx, cy), r, r)

    pen = QPen(col, 3.0, Qt.PenStyle.DashLine)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.translate(cx, cy)
    p.rotate(time_s * 42.0)
    p.drawEllipse(QPointF(0, 0), r * 0.92, r * 0.92)
    p.restore()
