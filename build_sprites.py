# -*- coding: utf-8 -*-
"""
将生成的 Q版雷克顿原图去白底（边缘泛洪 + 抗锯齿柔边去白halo），
统一缩放到 512x512 透明 PNG 画布并脚底对齐，同时输出一张深色棋盘格预览图用于人工质检。
"""

from __future__ import annotations

import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
SPRITE_DIR = BASE_DIR / "assets" / "sprites"
RAW_DIR = SPRITE_DIR / "raw"
SPRITE_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)

CANVAS = 512
FOOT_Y = 478

# 某些姿势的特殊缩放/对齐
CENTER_ALIGN_NAMES = {"drag"}
HEIGHT_SCALE = {
    "idle": 405,
    "walk1": 405,
    "walk2": 405,
    "w_strike": 405,
    "w_strike2": 405,
    "q_spin": 370,
    "e_dash": 385,
    "r_ult": 445,
    "happy": 415,
    "sleep": 375,
    "drag": 405,
}


def remove_white_bg_floodfill(img: Image.Image, white_thresh: int = 236, soft_band: int = 34) -> Image.Image:
    """
    1) 从四条边框做泛洪，识别所有与外部相连的近白背景像素（避免误删牙齿、绷带等内部白色！）
    2) 对被选中的背景边界邻域做软边缘透明度过渡 + 去白边颜色反混
    3) 额外检查被武器/手臂包围的“孤立纯白大空洞”（亮度>=250且色差<=6且面积足够大且不贴近暖色肤/牙齿）
    """
    rgba = np.array(img.convert("RGBA"), dtype=np.uint8)
    h, w, _ = rgba.shape
    rgb = rgba[:, :, :3].astype(np.int16)

    # 判断像素是否 "接近纯白"
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    sat = mx - mn
    is_near_white = (mn >= white_thresh) & (sat <= 24)

    # 从边框泛洪标记外部背景
    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if is_near_white[0, x] and not bg[0, x]:
            bg[0, x] = True
            q.append((0, x))
        if is_near_white[h - 1, x] and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_near_white[y, 0] and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if is_near_white[y, w - 1] and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_near_white[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    # 额外清除：武器/胳膊/尾巴围出来的纯白封闭空洞
    # JPEG 压缩会让边缘微灰，因此按 near-white (mn>=226, sat<=22) 找连通块，
    # 但只清除面积 >= 160 px 且核心像素 (至少40%) 达到纯白 (mn>=250, sat<=6) 的区域。
    # 牙齿面积极小，而米白腰布核心偏暖黄 (sat 大)，因此都会完好保留！
    hole_cand = (mn >= 226) & (sat <= 22) & (~bg)
    visited = np.zeros((h, w), dtype=bool)
    for sy in range(h):
        for sx in range(w):
            if hole_cand[sy, sx] and not visited[sy, sx]:
                comp = []
                pure_cnt = 0
                cq = deque([(sy, sx)])
                visited[sy, sx] = True
                while cq:
                    y, x = cq.popleft()
                    comp.append((y, x))
                    if mn[y, x] >= 250 and sat[y, x] <= 6:
                        pure_cnt += 1
                    for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                        if 0 <= ny < h and 0 <= nx < w and hole_cand[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            cq.append((ny, nx))
                if len(comp) >= 160 and (pure_cnt / len(comp)) >= 0.40:
                    for py, px in comp:
                        bg[py, px] = True

    alpha = np.full((h, w), 255, dtype=np.uint8)
    alpha[bg] = 0

    # 对紧邻背景 1-2px 的半白抗锯齿边做柔化，消除白边 halo
    padded = np.pad(bg, 1, mode="constant", constant_values=True)
    adj_bg = (
        padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
        | padded[:-2, :-2] | padded[:-2, 2:] | padded[2:, :-2] | padded[2:, 2:]
    )
    edge = (~bg) & adj_bg
    dist_from_white = 255.0 - mn.astype(np.float32)
    # 越接近纯白且饱和度越低的边缘像素，透明度越低
    fade = np.clip((dist_from_white + sat.astype(np.float32) * 1.4 - 16.0) / float(soft_band), 0.0, 1.0)
    edge_soft = edge & (mn >= 180) & (sat <= 38)
    alpha[edge_soft] = (fade[edge_soft] * 255.0).astype(np.uint8)

    # 第二圈轻度抗锯齿
    bg2 = alpha < 30
    pad2 = np.pad(bg2, 1, mode="constant", constant_values=True)
    adj_bg2 = pad2[:-2, 1:-1] | pad2[2:, 1:-1] | pad2[1:-1, :-2] | pad2[1:-1, 2:]
    edge2 = (~bg2) & adj_bg2 & (mn >= 218) & (sat <= 26)
    alpha[edge2] = np.minimum(alpha[edge2], (np.clip((255.0 - mn[edge2]) / 45.0, 0.25, 1.0) * 255.0).astype(np.uint8))

    out = rgba.copy()
    out[:, :, 3] = alpha
    # 去除半透明边缘像素的白底污染 (simple un-premultiply vs white)
    semi = (alpha > 0) & (alpha < 245)
    a_f = (alpha[semi].astype(np.float32) / 255.0)[:, None]
    orig = out[semi, :3].astype(np.float32)
    cleaned = np.clip((orig - (1.0 - a_f) * 255.0) / np.maximum(a_f, 0.22), 0.0, 255.0)
    out[semi, :3] = cleaned.astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def normalize_sprite(rgba_img: Image.Image, name: str) -> Image.Image:
    alpha = np.array(rgba_img)[:, :, 3]
    ys, xs = np.where(alpha > 20)
    if len(xs) == 0:
        raise ValueError(f"Empty cutout for {name}")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = rgba_img.crop((x0, y0, x1, y1))

    cw, ch = cropped.size
    target_h = HEIGHT_SCALE.get(name, 405)
    max_w = 468
    scale = min(target_h / ch, max_w / cw)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    px = (CANVAS - nw) // 2
    if name in CENTER_ALIGN_NAMES:
        py = (CANVAS - nh) // 2
    else:
        py = FOOT_Y - nh
    canvas.alpha_composite(resized, (px, py))
    return canvas


def build_preview_sheet(names: list[str]) -> None:
    cols = 5
    rows = (len(names) + cols - 1) // cols
    cell = 260
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (42, 46, 54, 255))
    draw = ImageDraw.Draw(sheet)
    # 暗棋盘格
    sq = 20
    for y in range(0, sheet.height, sq):
        for x in range(0, sheet.width, sq):
            if ((x // sq) + (y // sq)) % 2 == 0:
                draw.rectangle([x, y, x + sq, y + sq], fill=(58, 63, 74, 255))
    for i, name in enumerate(names):
        p = SPRITE_DIR / f"{name}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGBA").resize((cell - 20, cell - 20), Image.Resampling.LANCZOS)
        ox = (i % cols) * cell + 10
        oy = (i // cols) * cell + 10
        sheet.alpha_composite(im, (ox, oy))
        draw.rectangle([ox - 10, oy - 10, ox + cell - 10, oy + cell - 10], outline=(224, 178, 86, 160), width=1)
        draw.text((ox + 2, oy + 2), name, fill=(255, 240, 190, 255))
    out = SPRITE_DIR / "_preview_sheet.png"
    sheet.save(out)
    print(f"Preview saved: {out}")


def process_all(mapping: dict[str, str]) -> None:
    done = []
    for name, src in mapping.items():
        src_path = Path(src)
        if not src_path.exists():
            print(f"[SKIP] Missing {name}: {src}")
            continue
        dst_raw = RAW_DIR / f"{name}{src_path.suffix}"
        if src_path.resolve() != dst_raw.resolve():
            shutil.copy2(src_path, dst_raw)
        img = Image.open(dst_raw)
        cut = remove_white_bg_floodfill(img)
        norm = normalize_sprite(cut, name)
        out_path = SPRITE_DIR / f"{name}.png"
        norm.save(out_path, optimize=True)
        done.append(name)
        print(f"[OK] {name} -> {out_path}")
    if done:
        build_preview_sheet(done)


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) == 2 and sys.argv[1].endswith(".json"):
        data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        process_all(data)
    else:
        print("Usage: python build_sprites.py mapping.json")
