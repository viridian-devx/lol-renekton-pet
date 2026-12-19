# -*- coding: utf-8 -*-
"""
100% 原创程序化像素/矢量风“沙漠鳄鱼战士”动画生成脚本（零第三方版权资产）。
当用户刚克隆纯源码仓库、尚未导入自定义 .glb 模型时，自动生成全部 15 套兼容
manifest.json 的透明 PNG 动画精灵条，保证开箱即用、零崩溃！
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
ANIM_DIR = BASE_DIR / "assets" / "anims"
FRAME_SIZE = 360
FOOT_Y = 264


def _draw_croc(
    size: int = FRAME_SIZE,
    bob: float = 0.0,
    lean_deg: float = 0.0,
    jaw_open: float = 0.15,
    arm_angle: float = 0.0,
    blade_angle: float = -28.0,
    leg_phase: float = 0.0,
    tail_wag: float = 0.0,
    scale: float = 1.0,
    sleeping: bool = False,
    drag: bool = False,
    fury_glow: bool = False,
) -> Image.Image:
    ss = 720
    im = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    cx = ss // 2
    fy = int(ss * (FOOT_Y / FRAME_SIZE) + bob * 2.0)

    # 配色：原创沙漠鳄鱼战士（青灰绿鳞片、暗金护甲、琥珀眼、冷银新月刃）
    outline = (24, 20, 16, 255)
    skin_dark = (52, 86, 68, 255)
    skin_mid = (76, 122, 92, 255)
    skin_belly = (196, 182, 134, 255)
    armor_main = (118, 124, 128, 255)
    armor_gold = (204, 164, 78, 255)
    cloth = (58, 52, 96, 255)
    blade_edge = (228, 232, 236, 255)
    gem = (255, 86, 52, 255) if fury_glow else (56, 224, 146, 255)
    eye_col = (255, 96, 40, 255) if fury_glow else (255, 198, 48, 255)

    # 先画在子画布上方便整体旋转/缩放
    sub = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sub)

    if sleeping:
        # 蜷缩躺平睡姿 + 武器平放身旁
        sd.rounded_rectangle([cx - 175, fy - 42, cx + 170, fy - 8], radius=16, fill=blade_edge, outline=outline, width=5)
        sd.rounded_rectangle([cx - 110, fy - 34, cx + 110, fy - 16], radius=8, fill=armor_gold, outline=outline, width=3)
        sd.ellipse([cx - 22, fy - 36, cx + 22, fy - 12], fill=gem, outline=outline, width=3)
        # 尾巴
        sd.polygon([(cx + 60, fy - 48), (cx + 185, fy - 24), (cx + 165, fy - 6), (cx + 50, fy - 18)], fill=skin_dark, outline=outline, width=5)
        # 身体
        sd.ellipse([cx - 110, fy - 112, cx + 100, fy - 18], fill=skin_mid, outline=outline, width=6)
        sd.ellipse([cx - 60, fy - 108, cx + 70, fy - 34], fill=armor_main, outline=outline, width=5)
        # 头 (闭眼)
        sd.ellipse([cx - 155, fy - 102, cx - 50, fy - 30], fill=skin_mid, outline=outline, width=6)
        sd.polygon([(cx - 148, fy - 70), (cx - 210, fy - 52), (cx - 196, fy - 32), (cx - 128, fy - 38)], fill=skin_mid, outline=outline, width=5)
        sd.line([(cx - 125, fy - 72), (cx - 98, fy - 68)], fill=outline, width=6)
    else:
        # 粗壮尾巴 (在身体后方)
        tw_y = math.sin(tail_wag) * 28.0
        sd.polygon(
            [
                (cx + 16, fy - 126),
                (cx + 125, fy - 116 + tw_y * 0.6),
                (cx + 185, fy - 148 + tw_y),
                (cx + 150, fy - 92 + tw_y * 0.7),
                (cx + 22, fy - 78),
            ],
            fill=skin_dark,
            outline=outline,
            width=6,
        )
        # 背刺
        for k in range(3):
            sx = cx + 62 + k * 34
            sy = fy - 118 + tw_y * (0.25 * (k + 1))
            sd.polygon([(sx, sy), (sx + 10, sy - 20), (sx + 20, sy + 2)], fill=skin_mid, outline=outline, width=4)

        # 双腿 (支持踏步/悬空)
        lp1 = math.sin(leg_phase) * (24 if not drag else 18)
        lp2 = -lp1
        leg_drop = 26 if drag else 0
        for lx, off_x, off_y in ((cx - 40, lp1, 0), (cx + 28, lp2, leg_drop * 0.4)):
            sd.rounded_rectangle([lx - 20 + off_x * 0.4, fy - 98 + off_y, lx + 20 + off_x, fy - 14 + leg_drop + off_y], radius=14, fill=skin_mid, outline=outline, width=6)
            # 金属护胫
            sd.rounded_rectangle([lx - 22 + off_x * 0.6, fy - 60 + off_y, lx + 22 + off_x, fy - 24 + leg_drop + off_y], radius=8, fill=armor_main, outline=outline, width=4)
            # 利爪
            sd.ellipse([lx - 30 + off_x, fy - 24 + leg_drop + off_y, lx + 22 + off_x, fy + 2 + leg_drop + off_y], fill=skin_dark, outline=outline, width=5)

        # 战裙/腰带
        sd.rounded_rectangle([cx - 64, fy - 134, cx + 64, fy - 86], radius=12, fill=cloth, outline=outline, width=6)
        sd.rectangle([cx - 26, fy - 132, cx + 26, fy - 66], fill=armor_gold, outline=outline, width=5)

        # 倒三角肌肉躯干
        sd.polygon([(cx - 82, fy - 226), (cx + 82, fy - 226), (cx + 58, fy - 118), (cx - 58, fy - 118)], fill=skin_mid, outline=outline, width=6)
        sd.polygon([(cx - 42, fy - 216), (cx + 42, fy - 216), (cx + 32, fy - 128), (cx - 32, fy - 128)], fill=skin_belly, outline=outline, width=4)

        # 厚重银灰肩甲 + 金边
        sd.pieslice([cx - 108, fy - 252, cx - 22, fy - 166], 160, 360, fill=armor_main, outline=outline, width=6)
        sd.pieslice([cx + 22, fy - 252, cx + 108, fy - 166], 180, 380, fill=armor_main, outline=outline, width=6)
        sd.ellipse([cx - 20, fy - 234, cx + 20, fy - 206], fill=gem, outline=outline, width=4)

        # 鳄鱼头颅 + 头冠 + 张合下颌
        hx, hy = cx - 28, fy - 256
        sd.ellipse([hx - 54, hy - 44, hx + 66, hy + 38], fill=skin_mid, outline=outline, width=6)
        # 头盔护额
        sd.pieslice([hx - 48, hy - 54, hx + 62, hy + 20], 185, 355, fill=armor_main, outline=outline, width=6)
        sd.polygon([(hx - 2, hy - 48), (hx + 12, hy - 26), (hx - 16, hy - 26)], fill=gem, outline=outline, width=4)
        # 上颌长吻
        sd.polygon([(hx - 36, hy - 14), (hx - 134, hy - 2), (hx - 126, hy + 20), (hx - 28, hy + 18)], fill=skin_mid, outline=outline, width=6)
        # 下颌
        jaw_ang = 24 * jaw_open
        jy = int(jaw_ang * 1.1)
        sd.polygon([(hx - 28, hy + 16), (hx - 124, hy + 20 + jy), (hx - 110, hy + 36 + jy), (hx - 14, hy + 34)], fill=skin_dark, outline=outline, width=5)
        # 锯齿白牙
        for t in range(4):
            tx = hx - 48 - t * 20
            sd.polygon([(tx, hy + 16), (tx - 6, hy + 28), (tx - 12, hy + 16)], fill=(244, 240, 224, 255))
        # 凶狠眼睛
        sd.ellipse([hx - 32, hy - 22, hx - 4, hy + 0], fill=eye_col, outline=outline, width=4)
        sd.ellipse([hx - 22, hy - 18, hx - 14, hy - 4], fill=outline)

        # 左臂 (挥拳)
        ax1, ay1 = cx - 82, fy - 196
        la_rad = math.radians(-25 - arm_angle * 0.6)
        hx1 = ax1 + math.cos(la_rad) * 58
        hy1 = ay1 - math.sin(la_rad) * 58
        sd.line([(ax1, ay1), (hx1, hy1)], fill=outline, width=38)
        sd.line([(ax1, ay1), (hx1, hy1)], fill=skin_mid, width=26)
        sd.ellipse([hx1 - 22, hy1 - 22, hx1 + 22, hy1 + 22], fill=skin_dark, outline=outline, width=5)

        # 武器层 (新月巨刃，单独旋转后握在右手！)
        w_canvas = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
        wd = ImageDraw.Draw(w_canvas)
        gx, gy = cx + 92, fy - 170
        # 握杆
        wd.rounded_rectangle([gx - 12, gy - 98, gx + 12, gy + 98], radius=8, fill=cloth, outline=outline, width=5)
        # 月牙刀背金铜框与银白利刃
        wd.pieslice([gx - 110, gy - 150, gx + 148, gy + 150], -75, 75, fill=blade_edge, outline=outline, width=6)
        wd.pieslice([gx - 78, gy - 118, gx + 114, gy + 118], -72, 72, fill=armor_gold, outline=outline, width=5)
        # 抠空内月牙形成标志性握柄弧形
        wd.pieslice([gx - 38, gy - 92, gx + 80, gy + 92], -80, 80, fill=(0, 0, 0, 0), outline=outline, width=5)
        wd.ellipse([gx + 80, gy - 16, gx + 112, gy + 16], fill=gem, outline=outline, width=4)
        w_rot = w_canvas.rotate(blade_angle, resample=Image.Resampling.BICUBIC, center=(gx, gy))

        # 右臂
        ax2, ay2 = cx + 76, fy - 196
        ra_rad = math.radians(20 + arm_angle)
        hx2 = ax2 + math.cos(ra_rad) * 34
        hy2 = ay2 - math.sin(ra_rad) * 34
        sd.line([(ax2, ay2), (hx2, hy2)], fill=outline, width=38)
        sd.line([(ax2, ay2), (hx2, hy2)], fill=skin_mid, width=26)
        sub.alpha_composite(w_rot)
        sd.ellipse([hx2 - 20, hy2 - 20, hx2 + 20, hy2 + 20], fill=skin_dark, outline=outline, width=5)

    if lean_deg:
        sub = sub.rotate(lean_deg, resample=Image.Resampling.BICUBIC, center=(cx, fy))
    if abs(scale - 1.0) > 1e-3:
        nw = max(1, int(ss * scale))
        nh = max(1, int(ss * scale))
        scaled = sub.resize((nw, nh), Image.Resampling.LANCZOS)
        tmp = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
        tmp.alpha_composite(scaled, ((ss - nw) // 2, fy - int((fy / ss) * nh)))
        sub = tmp

    im.alpha_composite(sub)
    # 柔化至目标帧尺寸
    d_final = im.resize((size, size), Image.Resampling.LANCZOS)
    return d_final


def generate_all(out_dir: Path = ANIM_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("idle1", 8, 2.4, True),
        ("idle2", 6, 2.0, True),
        ("run", 8, 0.72, True),
        ("attack1", 8, 0.90, False),
        ("spell1_q", 10, 0.85, False),
        ("spell2_w", 10, 1.05, False),
        ("spell2b_w_emp", 12, 1.30, False),
        ("spell3_e", 8, 0.72, False),
        ("spell4_r", 10, 1.00, False),
        ("taunt", 8, 1.80, False),
        ("laugh", 8, 1.60, False),
        ("dance", 10, 2.00, True),
        ("joke", 8, 1.80, False),
        ("death_pose", 1, 1.00, False),
        ("drag_pose", 1, 1.00, False),
    ]

    manifest = {"frame_size": FRAME_SIZE, "foot_y": FOOT_Y, "source": "procedural_original", "anims": {}}
    for name, n_frames, dur, loop in specs:
        strip = Image.new("RGBA", (FRAME_SIZE * n_frames, FRAME_SIZE), (0, 0, 0, 0))
        for i in range(n_frames):
            u = i / max(1, n_frames if loop else n_frames - 1)
            ph = u * 2.0 * math.pi
            kw: dict = {}
            if name in ("idle1", "idle2"):
                kw = dict(bob=math.sin(ph) * 3.0, jaw_open=0.12 + 0.1 * math.sin(ph), tail_wag=ph, blade_angle=-22 + 5 * math.sin(ph))
            elif name == "run":
                kw = dict(bob=-abs(math.sin(ph)) * 8.0, lean_deg=12, leg_phase=ph, arm_angle=math.sin(ph) * 28, blade_angle=-36 + math.sin(ph) * 14, tail_wag=ph)
            elif name == "attack1":
                kw = dict(lean_deg=10 * math.sin(u * math.pi), jaw_open=0.45, arm_angle=math.sin(u * math.pi) * 65, blade_angle=48 - u * 165)
            elif name == "spell1_q":
                kw = dict(bob=-math.sin(u * math.pi) * 18, lean_deg=math.sin(ph) * 16, jaw_open=0.6, blade_angle=u * 360, arm_angle=40)
            elif name == "spell2_w":
                swing = math.sin(u * math.pi * 2.0) * 105
                kw = dict(lean_deg=16 * math.sin(u * math.pi), jaw_open=0.8, arm_angle=swing * 0.5, blade_angle=swing + 12)
            elif name == "spell2b_w_emp":
                swing = math.sin(u * math.pi * 3.0) * 120
                kw = dict(lean_deg=18 * math.sin(u * math.pi), jaw_open=0.95, arm_angle=swing * 0.5, blade_angle=swing, fury_glow=True, scale=1.08)
            elif name == "spell3_e":
                kw = dict(lean_deg=24, bob=6, leg_phase=ph, blade_angle=-68, jaw_open=0.55)
            elif name == "spell4_r":
                kw = dict(bob=-math.sin(u * math.pi) * 10, lean_deg=-8 * math.sin(u * math.pi), jaw_open=1.0, blade_angle=82 * math.sin(u * math.pi), arm_angle=60, fury_glow=True, scale=1.0 + 0.14 * math.sin(u * math.pi))
            elif name in ("taunt", "laugh"):
                kw = dict(bob=-abs(math.sin(ph * 2)) * 9, jaw_open=0.85, arm_angle=45 + math.sin(ph * 2) * 20, blade_angle=-12)
            elif name == "dance":
                kw = dict(bob=-abs(math.sin(ph * 2)) * 10, lean_deg=math.sin(ph * 2) * 10, leg_phase=ph * 2, arm_angle=math.sin(ph * 2) * 35, blade_angle=math.sin(ph) * 40)
            elif name == "joke":
                kw = dict(bob=math.sin(ph) * 4, lean_deg=-6, jaw_open=0.5 + 0.35 * abs(math.sin(ph)), blade_angle=-4)
            elif name == "death_pose":
                kw = dict(sleeping=True)
            elif name == "drag_pose":
                kw = dict(drag=True, jaw_open=0.65, blade_angle=22)

            frame = _draw_croc(**kw)
            strip.alpha_composite(frame, (i * FRAME_SIZE, 0))

        strip.save(out_dir / f"{name}.png", optimize=True)
        manifest["anims"][name] = {"file": f"{name}.png", "frames": n_frames, "duration": dur, "loop": loop}

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Generated {len(specs)} original procedural animations -> {out_dir}")


if __name__ == "__main__":
    generate_all()
