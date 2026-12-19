# -*- coding: utf-8 -*-
"""
使用 Riot Games 官方 League of Legends 雷克顿 3D 模型 (renekton.skn) 与官方贴图 (renekton_base_tx_cm.png)，
基于真实骨骼权重进行分层正向运动学 (FK) + 线性蒙皮 (LBS) 摆姿，
渲染 2x 超采样抗锯齿、带光照与细腻描边的透明 PNG 多帧动作立绘！
"""

from __future__ import annotations

import math
import shutil
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = Path(__file__).resolve().parent
OFFICIAL_DIR = BASE_DIR / "assets" / "official"
OUT_SPRITES = BASE_DIR / "assets" / "sprites"
OUT_ICONS = BASE_DIR / "assets" / "icons"
OUT_SPRITES.mkdir(parents=True, exist_ok=True)
OUT_ICONS.mkdir(parents=True, exist_ok=True)

SKN_PATH = OFFICIAL_DIR / "renekton.skn"
TEX_PATH = OFFICIAL_DIR / "renekton_base_tx_cm.png"


# ---------- 数学工具 ----------

def rot_x(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32)


def rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32)


def rot_z(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float32)


def euler(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    return rot_y(ry) @ rot_x(rx) @ rot_z(rz)


def mat4_trs(t: tuple[float, float, float], r3: np.ndarray, s: tuple[float, float, float] = (1, 1, 1)) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[:3, :3] = r3 @ np.diag(np.array(s, dtype=np.float32))
    m[:3, 3] = np.array(t, dtype=np.float32)
    return m


def mat4_pivot_rot(pivot: tuple[float, float, float], r3: np.ndarray, trans: tuple[float, float, float] = (0, 0, 0), scale: tuple[float, float, float] = (1, 1, 1)) -> np.ndarray:
    p = np.array(pivot, dtype=np.float32)
    t_neg = np.eye(4, dtype=np.float32); t_neg[:3, 3] = -p
    rs = np.eye(4, dtype=np.float32); rs[:3, :3] = r3 @ np.diag(np.array(scale, dtype=np.float32))
    t_pos = np.eye(4, dtype=np.float32); t_pos[:3, 3] = p + np.array(trans, dtype=np.float32)
    return t_pos @ rs @ t_neg


# ---------- 加载 SKN 网格 ----------

def load_skn(path: Path):
    data = path.read_bytes()
    magic, major, minor = struct.unpack_from("<IHH", data, 0)
    assert magic == 0x112233, f"Bad SKN magic: {hex(magic)}"
    off = 8
    num_sub, = struct.unpack_from("<I", data, off); off += 4 + num_sub * 80
    _flags, num_idx, num_v, v_size, _vtype = struct.unpack_from("<IIIII", data, off); off += 20 + 40
    indices = np.frombuffer(data, dtype="<u2", count=num_idx, offset=off).reshape(-1, 3).astype(np.int32)
    off += num_idx * 2

    pos = np.zeros((num_v, 3), dtype=np.float32)
    bidx = np.zeros((num_v, 4), dtype=np.int32)
    bw = np.zeros((num_v, 4), dtype=np.float32)
    norm = np.zeros((num_v, 3), dtype=np.float32)
    uv = np.zeros((num_v, 2), dtype=np.float32)
    for i in range(num_v):
        base = off + i * v_size
        pos[i] = struct.unpack_from("<3f", data, base)
        bidx[i] = list(data[base + 12 : base + 16])
        bw[i] = struct.unpack_from("<4f", data, base + 16)
        norm[i] = struct.unpack_from("<3f", data, base + 32)
        uv[i] = struct.unpack_from("<2f", data, base + 44)
    # 权重归一化
    wsum = bw.sum(axis=1, keepdims=True)
    bw = np.where(wsum > 1e-6, bw / np.maximum(wsum, 1e-6), 0.0)
    return pos, bidx, bw, norm, uv, indices


# ---------- 定义官方骨骼逻辑分组与关节枢轴 ----------

GROUPS = {
    "weapon": [0],
    "pelvis": [1, 2, 3, 4, 7, 8, 12, 13, 29, 30],
    "chest": [5, 6],
    "head": [10, 11],
    "jaw": [27, 28],
    "tongue": [50, 51, 52, 53, 54, 55, 56],
    # 角色自身右臂 (-X，面对镜头在左侧)
    "r_upper": [15, 16],
    "r_forearm": [17],
    "r_hand": [18, 19, 20, 24, 25],
    # 角色自身左臂 (+X，面对镜头在右侧，默认紧邻巨刃)
    "l_upper": [33],
    "l_forearm": [34],
    "l_hand": [35, 36, 37, 41, 42],
    # 腿部
    "r_thigh": [21, 22],
    "r_calf": [23],
    "r_foot": [26],
    "l_thigh": [38, 39],
    "l_calf": [40],
    "l_foot": [43],
    # 尾巴 5 段
    "tail1": [45],
    "tail2": [46],
    "tail3": [47],
    "tail4": [48],
    "tail5": [49],
}

BONE_TO_GROUP: dict[int, str] = {}
for g, bs in GROUPS.items():
    for b in bs:
        BONE_TO_GROUP[b] = g

PIVOTS = {
    "pelvis": (0.0, 56.0, 0.0),
    "chest": (0.0, 74.0, 0.0),
    "head": (0.0, 108.0, 14.0),
    "jaw": (0.0, 102.0, 20.0),
    "tongue": (0.0, 104.0, 20.0),
    "r_upper": (-20.0, 102.0, -4.0),
    "r_forearm": (-39.0, 81.0, -6.0),
    "r_hand": (-53.0, 53.0, -2.0),
    "l_upper": (20.0, 102.0, -4.0),
    "l_forearm": (39.0, 81.0, -6.0),
    "l_hand": (53.0, 53.0, -2.0),
    "r_thigh": (-15.0, 38.0, 4.0),
    "r_calf": (-16.0, 15.0, 2.0),
    "r_foot": (-18.0, 5.0, 8.0),
    "l_thigh": (15.0, 38.0, 4.0),
    "l_calf": (16.0, 15.0, 2.0),
    "l_foot": (18.0, 5.0, 8.0),
    "tail1": (0.0, 46.0, -18.0),
    "tail2": (0.0, 20.0, -26.0),
    "tail3": (0.0, -4.0, -36.0),
    "tail4": (0.0, -21.0, -44.0),
    "tail5": (0.0, -39.0, -51.0),
}

# 武器握把中心 (Bone 0 本地)
WEAPON_GRIP = np.array([55.4, 81.4, 0.0], dtype=np.float32)
L_HAND_HOLD = np.array([54.5, 41.5, 2.0], dtype=np.float32)
R_HAND_HOLD = np.array([-54.5, 41.5, 2.0], dtype=np.float32)


def solve_pose_mats(pose: dict) -> dict[str, np.ndarray]:
    """根据分层姿态参数计算每个骨骼组的世界变换矩阵 4x4。"""
    def g_rot(name: str, default=(0, 0, 0)) -> np.ndarray:
        rx, ry, rz = pose.get(name, default)
        return euler(rx, ry, rz)

    m_root = mat4_trs(pose.get("root_t", (0, 0, 0)), euler(*pose.get("root_r", (0, 0, 0))))
    m_pelvis = m_root @ mat4_pivot_rot(PIVOTS["pelvis"], g_rot("pelvis"))
    m_chest = m_pelvis @ mat4_pivot_rot(PIVOTS["chest"], g_rot("chest"))
    m_head = m_chest @ mat4_pivot_rot(PIVOTS["head"], g_rot("head"))
    m_jaw = m_head @ mat4_pivot_rot(PIVOTS["jaw"], g_rot("jaw"))

    # 舌头：默认缩进嘴里隐藏！咆哮时才伸出一部分
    tongue_scale = pose.get("tongue_scale", (0.55, 0.45, 0.16))
    m_tongue = m_jaw @ mat4_pivot_rot(PIVOTS["tongue"], g_rot("tongue"), scale=tongue_scale)

    # 双臂
    m_r_up = m_chest @ mat4_pivot_rot(PIVOTS["r_upper"], g_rot("r_upper"))
    m_r_fa = m_r_up @ mat4_pivot_rot(PIVOTS["r_forearm"], g_rot("r_forearm"))
    m_r_ha = m_r_fa @ mat4_pivot_rot(PIVOTS["r_hand"], g_rot("r_hand"))

    m_l_up = m_chest @ mat4_pivot_rot(PIVOTS["l_upper"], g_rot("l_upper"))
    m_l_fa = m_l_up @ mat4_pivot_rot(PIVOTS["l_forearm"], g_rot("l_forearm"))
    m_l_ha = m_l_fa @ mat4_pivot_rot(PIVOTS["l_hand"], g_rot("l_hand"))

    # 双腿
    m_r_th = m_pelvis @ mat4_pivot_rot(PIVOTS["r_thigh"], g_rot("r_thigh"))
    m_r_ca = m_r_th @ mat4_pivot_rot(PIVOTS["r_calf"], g_rot("r_calf"))
    m_r_fo = m_r_ca @ mat4_pivot_rot(PIVOTS["r_foot"], g_rot("r_foot"))

    m_l_th = m_pelvis @ mat4_pivot_rot(PIVOTS["l_thigh"], g_rot("l_thigh"))
    m_l_ca = m_l_th @ mat4_pivot_rot(PIVOTS["l_calf"], g_rot("l_calf"))
    m_l_fo = m_l_ca @ mat4_pivot_rot(PIVOTS["l_foot"], g_rot("l_foot"))

    # 尾巴默认向后水平抬起（右手定则：-Y/-Z 绕 +X 正向旋转会抬向身后 -Z！）
    t_def = pose.get("tail_bend", (64, -12, 0))
    m_t1 = m_pelvis @ mat4_pivot_rot(PIVOTS["tail1"], euler(*pose.get("tail1", t_def)))
    m_t2 = m_t1 @ mat4_pivot_rot(PIVOTS["tail2"], euler(*pose.get("tail2", (10, -8, 0))))
    m_t3 = m_t2 @ mat4_pivot_rot(PIVOTS["tail3"], euler(*pose.get("tail3", (6, -10, 0))))
    m_t4 = m_t3 @ mat4_pivot_rot(PIVOTS["tail4"], euler(*pose.get("tail4", (-4, -12, 0))))
    m_t5 = m_t4 @ mat4_pivot_rot(PIVOTS["tail5"], euler(*pose.get("tail5", (-8, -10, 0))))

    # 巨刃严格握在左手或右手掌心！
    w_hand = pose.get("weapon_hand", "l_hand")
    if w_hand == "world":
        # 睡觉时把武器平放在脚边地面上
        w_t = np.eye(4, dtype=np.float32); w_t[:3, 3] = -WEAPON_GRIP
        w_m = mat4_trs(pose.get("weapon_pos", (40, 8, 12)), euler(*pose.get("weapon_r", (86, -24, 18))))
        m_weapon = m_root @ w_m @ w_t
    else:
        parent_m = m_l_ha if w_hand == "l_hand" else m_r_ha
        hold = L_HAND_HOLD if w_hand == "l_hand" else R_HAND_HOLD
        w_t = np.eye(4, dtype=np.float32); w_t[:3, 3] = -WEAPON_GRIP
        w_loc = mat4_trs(
            tuple(hold + np.array(pose.get("weapon_offset", (0, 0, 0)), dtype=np.float32)),
            euler(*pose.get("weapon_r", (0, 0, 0))),
            pose.get("weapon_scale", (1.06, 1.06, 1.06)),
        )
        m_weapon = parent_m @ w_loc @ w_t

    return {
        "weapon": m_weapon,
        "pelvis": m_pelvis,
        "chest": m_chest,
        "head": m_head,
        "jaw": m_jaw,
        "tongue": m_tongue,
        "r_upper": m_r_up,
        "r_forearm": m_r_fa,
        "r_hand": m_r_ha,
        "l_upper": m_l_up,
        "l_forearm": m_l_fa,
        "l_hand": m_l_ha,
        "r_thigh": m_r_th,
        "r_calf": m_r_ca,
        "r_foot": m_r_fo,
        "l_thigh": m_l_th,
        "l_calf": m_l_ca,
        "l_foot": m_l_fo,
        "tail1": m_t1,
        "tail2": m_t2,
        "tail3": m_t3,
        "tail4": m_t4,
        "tail5": m_t5,
    }


def apply_skinning(pos, norm, bidx, bw, group_mats: dict[str, np.ndarray]):
    n = pos.shape[0]
    bone_mats = np.repeat(np.eye(4, dtype=np.float32)[None, :, :], 64, axis=0)
    for b, g in BONE_TO_GROUP.items():
        bone_mats[b] = group_mats[g]

    out_p = np.zeros((n, 3), dtype=np.float32)
    out_n = np.zeros((n, 3), dtype=np.float32)
    ph = np.concatenate([pos, np.ones((n, 1), dtype=np.float32)], axis=1)
    for k in range(4):
        idx = bidx[:, k]
        w = bw[:, k:k+1]
        if (w <= 1e-6).all():
            continue
        mats = bone_mats[idx]  # (n, 4, 4)
        tp = np.einsum("nij,nj->ni", mats[:, :3, :], ph)
        tn = np.einsum("nij,nj->ni", mats[:, :3, :3], norm)
        out_p += tp * w
        out_n += tn * w

    nl = np.linalg.norm(out_n, axis=1, keepdims=True)
    out_n = out_n / np.maximum(nl, 1e-6)
    return out_p, out_n


# ---------- 2x 超采样带光照 + 双线性采样 + 描边光栅化 ----------

def rasterize(
    verts: np.ndarray,
    norms: np.ndarray,
    uv: np.ndarray,
    faces: np.ndarray,
    tex: np.ndarray,
    yaw_deg: float = -34.0,
    pitch_deg: float = 12.0,
    ss_size: int = 860,
    out_size: int = 512,
    fury_tint: float = 0.0,
    sleep_dim: bool = False,
    fixed_scale: float | None = None,
    fixed_center: tuple[float, float, float] | None = None,
    foot_y: int = 478,
    center_align: bool = False,
) -> tuple[Image.Image, float, tuple[float, float, float]]:
    th, tw, _ = tex.shape
    cam_r = rot_x(pitch_deg) @ rot_y(yaw_deg)

    if fixed_center is None:
        center = (verts.min(axis=0) + verts.max(axis=0)) * 0.5
        center = tuple(float(c) for c in center)
    else:
        center = fixed_center

    c_arr = np.array(center, dtype=np.float32)
    P = (verts - c_arr) @ cam_r.T
    N = norms @ cam_r.T

    if fixed_scale is None:
        w_ext = float(P[:, 0].max() - P[:, 0].min())
        h_ext = float(P[:, 1].max() - P[:, 1].min())
        ext = max(w_ext, h_ext, 1.0)
        scale = (ss_size * 0.84) / ext
    else:
        scale = fixed_scale

    sx_p = P[:, 0] * scale + ss_size * 0.5
    sy_p = -P[:, 1] * scale + ss_size * 0.5
    sz_p = P[:, 2]

    # 暖金主光 + 冷青环境补光
    light_dir = np.array([-0.42, 0.55, 0.72], dtype=np.float32)
    light_dir /= np.linalg.norm(light_dir)
    rim_dir = np.array([0.65, 0.35, -0.65], dtype=np.float32)
    rim_dir /= np.linalg.norm(rim_dir)

    img = np.zeros((ss_size, ss_size, 4), dtype=np.float32)
    zbuf = np.full((ss_size, ss_size), -1e9, dtype=np.float32)

    # 预计算顶点法线光照系数（保留 LOL 原汁原味色泽，提亮金属刃边与绿宝石）
    ndotl = np.clip(N @ light_dir, 0.0, 1.0)
    rim = np.clip(np.abs(N @ rim_dir), 0.0, 1.0) ** 3.0 * 0.20
    shade_v = 0.80 + 0.44 * ndotl + rim
    tex_f = tex.astype(np.float32)

    for tri in faces:
        i0, i1, i2 = int(tri[0]), int(tri[1]), int(tri[2])
        x0, y0, z0 = sx_p[i0], sy_p[i0], sz_p[i0]
        x1, y1, z1 = sx_p[i1], sy_p[i1], sz_p[i1]
        x2, y2, z2 = sx_p[i2], sy_p[i2], sz_p[i2]
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-4:
            continue
        minx = max(0, int(math.floor(min(x0, x1, x2))))
        maxx = min(ss_size - 1, int(math.ceil(max(x0, x1, x2))))
        miny = max(0, int(math.floor(min(y0, y1, y2))))
        maxy = min(ss_size - 1, int(math.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            continue

        xs = np.arange(minx, maxx + 1, dtype=np.float32)[None, :]
        ys = np.arange(miny, maxy + 1, dtype=np.float32)[:, None]
        l0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / denom
        l1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / denom
        l2 = 1.0 - l0 - l1
        inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not inside.any():
            continue
        z = l0 * z0 + l1 * z1 + l2 * z2
        sub_z = zbuf[miny : maxy + 1, minx : maxx + 1]
        upd = inside & (z > sub_z)
        if not upd.any():
            continue
        sub_z[upd] = z[upd]

        u = l0[upd] * uv[i0, 0] + l1[upd] * uv[i1, 0] + l2[upd] * uv[i2, 0]
        v = l0[upd] * uv[i0, 1] + l1[upd] * uv[i1, 1] + l2[upd] * uv[i2, 1]
        # 双线性采样官方 PNG 贴图 (Riot PNG 的 V 不需要翻转!)
        fx = np.clip(u * (tw - 1), 0.0, tw - 1.001)
        fy = np.clip(v * (th - 1), 0.0, th - 1.001)
        ix = fx.astype(np.int32)
        iy = fy.astype(np.int32)
        dx = (fx - ix)[:, None]
        dy = (fy - iy)[:, None]
        c00 = tex_f[iy, ix]
        c10 = tex_f[iy, ix + 1]
        c01 = tex_f[iy + 1, ix]
        c11 = tex_f[iy + 1, ix + 1]
        col = (
            c00 * (1 - dx) * (1 - dy)
            + c10 * dx * (1 - dy)
            + c01 * (1 - dx) * dy
            + c11 * dx * dy
        )

        sh = (l0[upd] * shade_v[i0] + l1[upd] * shade_v[i1] + l2[upd] * shade_v[i2])[:, None]
        rgb = col[:, :3] * sh
        # 提升对比度与色彩饱和，使模型在桌面更鲜亮抓眼
        rgb = np.clip((rgb - 128.0) * 1.12 + 135.0, 0.0, 255.0)
        if fury_tint > 0.0:
            rgb[:, 0] = np.clip(rgb[:, 0] * (1.0 + 0.16 * fury_tint) + 18 * fury_tint, 0, 255)
            rgb[:, 1] = np.clip(rgb[:, 1] * (1.0 - 0.06 * fury_tint), 0, 255)
            rgb[:, 2] = np.clip(rgb[:, 2] * (1.0 - 0.10 * fury_tint), 0, 255)
        if sleep_dim:
            rgb = rgb * np.array([0.80, 0.84, 0.92], dtype=np.float32)

        sub_img = img[miny : maxy + 1, minx : maxx + 1]
        sub_img[upd, :3] = rgb
        sub_img[upd, 3] = 255.0

    pil_ss = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA")

    # 细腻暗金/黑棕轮廓描边（保证深色/浅色壁纸都清晰锐利）
    alpha = pil_ss.split()[3]
    expanded = alpha.filter(ImageFilter.MaxFilter(5))
    outline = Image.new("RGBA", pil_ss.size, (22, 18, 14, 0))
    outline.putalpha(expanded)
    comp = Image.new("RGBA", pil_ss.size, (0, 0, 0, 0))
    comp.alpha_composite(outline)
    comp.alpha_composite(pil_ss)

    # 裁剪并按固定基准或自身对齐放到 out_size 画布
    a_arr = np.array(comp)[:, :, 3]
    ys, xs = np.where(a_arr > 24)
    crop = comp.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    # 缩放到 out_size
    if fixed_scale is not None:
        final_ss = comp.resize((out_size, out_size), Image.Resampling.LANCZOS)
        # 确保底部脚落在 foot_y 附近
        fa = np.array(final_ss)[:, :, 3]
        fys, fxs = np.where(fa > 20)
        if len(fys) > 0:
            dy = (out_size // 2 - (int(fys.min()) + int(fys.max())) // 2) if center_align else (foot_y - int(fys.max()))
            dx = out_size // 2 - (int(fxs.min()) + int(fxs.max())) // 2
            canvas = Image.new("RGBA", (out_size, out_size), (0, 0, 0, 0))
            canvas.alpha_composite(final_ss, (dx, dy))
            return canvas, scale, center
        return final_ss, scale, center

    cw, ch = crop.size
    sc = min(440.0 / ch, 470.0 / cw)
    resized = crop.resize((max(1, int(cw * sc)), max(1, int(ch * sc))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (out_size, out_size), (0, 0, 0, 0))
    px = (out_size - resized.width) // 2
    py = (out_size - resized.height) // 2 if center_align else (foot_y - resized.height)
    canvas.alpha_composite(resized, (px, py))
    return canvas, scale, center


# ---------- 所有 LOL 经典雷克顿动作姿势 ----------
# 注意：我们默认视角朝左前方 (yaw = -148° / 或镜像使角色朝左!)
# 在 SKN 原始坐标里角色面朝 +Z, 左臂在 +X, 右臂在 -X, 巨刃在 +X (左臂旁)。
# yaw = -36° 时角色面朝画面左下方 (+Z 转向 -X), 巨刃在画面右侧/肩后，极其霸气！

DEFAULT_YAW = -32.0
DEFAULT_PITCH = 10.0

POSES = {
    # 站姿：霸气微微前倾驼背，巨刃斜握身侧，嘴微张露出利齿！
    "idle": dict(
        root_r=(0, 0, 0),
        pelvis=(8, 0, 0),
        chest=(12, -10, 0),
        head=(-8, 12, 0),
        jaw=(10, 0, 0),
        r_upper=(14, 14, 24),
        r_forearm=(-44, 0, 0),
        r_hand=(-10, 0, 0),
        l_upper=(-10, -16, -24),
        l_forearm=(-38, 12, 0),
        l_hand=(-8, 10, 0),
        weapon_r=(-22, 16, 18),
        weapon_offset=(4, 2, 10),
        r_thigh=(-10, 6, 4), r_calf=(12, 0, 0),
        l_thigh=(6, -12, -4), l_calf=(10, 0, 0),
    ),
    # 站姿呼吸帧2：胸口微鼓、下颌稍开、尾梢轻摆
    "idle2": dict(
        root_t=(0, 3, 0),
        pelvis=(6, 4, 0),
        chest=(10, -14, 0),
        head=(-6, 16, 0),
        jaw=(16, 0, 0),
        r_upper=(18, 12, 28),
        r_forearm=(-48, 0, 0),
        l_upper=(-14, -18, -28),
        l_forearm=(-42, 10, 0),
        weapon_r=(-18, 18, 22),
        weapon_offset=(4, 2, 10),
        r_thigh=(-10, 6, 4), r_calf=(12, 0, 0),
        l_thigh=(6, -12, -4), l_calf=(10, 0, 0),
        tail1=(62, 10, 0),
        tail3=(8, 14, 0),
    ),
    # 跑步/巡逻 4 帧真实踏步循环
    "walk1": dict(
        root_t=(0, 4, 0),
        pelvis=(12, -8, 0),
        chest=(16, 12, 0),
        head=(-14, -4, 0),
        jaw=(12, 0, 0),
        r_upper=(-26, 8, 20), r_forearm=(-48, 0, 0),
        l_upper=(24, -10, -24), l_forearm=(-36, 0, 0),
        weapon_r=(20, 12, 24), weapon_offset=(2, 0, 8),
        r_thigh=(30, 0, 2), r_calf=(16, 0, 0),
        l_thigh=(-34, 0, -2), l_calf=(32, 0, 0),
        tail1=(66, 16, 0), tail3=(6, 14, 0),
    ),
    "walk2": dict(
        root_t=(0, -3, 0),
        pelvis=(14, 0, 0),
        chest=(18, 0, 0),
        head=(-14, 0, 0),
        jaw=(10, 0, 0),
        r_upper=(2, 8, 24), r_forearm=(-52, 0, 0),
        l_upper=(2, -10, -24), l_forearm=(-42, 0, 0),
        weapon_r=(14, 16, 22), weapon_offset=(2, 0, 8),
        r_thigh=(-4, 0, 2), r_calf=(24, 0, 0),
        l_thigh=(6, 0, -2), l_calf=(18, 0, 0),
        tail1=(64, 0, 0), tail3=(8, -4, 0),
    ),
    "walk3": dict(
        root_t=(0, 4, 0),
        pelvis=(12, 8, 0),
        chest=(16, -12, 0),
        head=(-14, 4, 0),
        jaw=(12, 0, 0),
        r_upper=(26, 8, 22), r_forearm=(-38, 0, 0),
        l_upper=(-22, -10, -24), l_forearm=(-50, 0, 0),
        weapon_r=(-18, 12, 18), weapon_offset=(2, 0, 8),
        r_thigh=(-34, 0, 2), r_calf=(32, 0, 0),
        l_thigh=(30, 0, -2), l_calf=(16, 0, 0),
        tail1=(66, -16, 0), tail3=(6, -14, 0),
    ),
    "walk4": dict(
        root_t=(0, -3, 0),
        pelvis=(14, 0, 0),
        chest=(18, 0, 0),
        head=(-14, 0, 0),
        jaw=(10, 0, 0),
        r_upper=(-4, 8, 24), r_forearm=(-48, 0, 0),
        l_upper=(-4, -10, -24), l_forearm=(-42, 0, 0),
        weapon_r=(-6, 16, 20), weapon_offset=(2, 0, 8),
        r_thigh=(6, 0, 2), r_calf=(18, 0, 0),
        l_thigh=(-4, 0, -2), l_calf=(24, 0, 0),
        tail1=(64, 0, 0), tail3=(8, 4, 0),
    ),
    # W 技能「冷酷捕猎」：蓄力高举 -> 怒吼劈砍 -> 反手横斩！
    "w_windup": dict(
        pelvis=(8, -16, 0),
        chest=(-6, -24, -6),
        head=(-8, 28, 0),
        jaw=(28, 0, 0),
        tongue_scale=(0.66, 0.52, 0.38),
        r_upper=(-28, 18, 36), r_forearm=(-55, 0, 0),
        l_upper=(-98, -16, -34), l_forearm=(-26, 14, 0),
        weapon_r=(-24, -22, -28), weapon_offset=(4, 4, 8),
        r_thigh=(-14, 8, 6), r_calf=(22, 0, 0),
        l_thigh=(14, -8, -6), l_calf=(18, 0, 0),
        tail1=(62, 24, 0),
    ),
    "w_strike": dict(
        root_t=(0, -4, 12),
        pelvis=(18, -18, 0),
        chest=(22, -26, -8),
        head=(-18, 24, 0),
        jaw=(34, 0, 0),
        tongue_scale=(0.68, 0.55, 0.44),
        r_upper=(24, 16, 36), r_forearm=(-34, 0, 0),
        l_upper=(-52, -32, -16), l_forearm=(-16, 0, 0),
        weapon_r=(48, -22, 68), weapon_offset=(0, -2, 10),
        r_thigh=(-20, 12, 8), r_calf=(24, 0, 0),
        l_thigh=(20, -12, -8), l_calf=(20, 0, 0),
        tail1=(70, -26, 0),
    ),
    "w_strike2": dict(
        root_t=(0, -2, 10),
        pelvis=(14, -24, 0),
        chest=(18, -34, -6),
        head=(-16, 28, 0),
        jaw=(30, 0, 0),
        tongue_scale=(0.68, 0.55, 0.44),
        r_upper=(-32, 18, 42), r_forearm=(-45, 0, 0),
        l_upper=(-68, -42, -32), l_forearm=(-12, 0, 0),
        weapon_r=(88, -28, 42), weapon_offset=(0, -2, 10),
        r_thigh=(16, 8, 8), r_calf=(22, 0, 0),
        l_thigh=(-24, -10, -8), l_calf=(24, 0, 0),
        tail1=(68, 26, 0),
    ),
    # Q 技能「巨鳄狂袭」4帧 360° 旋风斩（巨刃水平甩出！）
    "q_spin_0": dict(
        root_t=(0, -8, 0), pelvis=(18, 0, 0), chest=(20, 0, 0),
        head=(-14, 0, 0), jaw=(24, 0, 0),
        l_upper=(-68, -28, -56), l_forearm=(-10, 0, 0),
        r_upper=(-48, 22, 36), r_forearm=(-32, 0, 0),
        weapon_r=(86, 0, 68), weapon_offset=(0, 0, 8),
        r_thigh=(-24, 12, 12), r_calf=(34, 0, 0),
        l_thigh=(-24, -12, -12), l_calf=(34, 0, 0),
        tail1=(66, 0, 0),
    ),
    # E 技能「横冲直撞」：压低身体极速前冲，巨刃拖在身后！
    "e_dash": dict(
        root_t=(0, -10, 0),
        pelvis=(32, 10, 0),
        chest=(28, 12, 0),
        head=(-36, -10, 0),
        jaw=(26, 0, 0),
        tongue_scale=(0.65, 0.50, 0.36),
        r_upper=(-28, 16, 26), r_forearm=(-56, 0, 0),
        l_upper=(42, -24, -38), l_forearm=(-26, 0, 0),
        weapon_r=(66, 24, 24), weapon_offset=(0, 0, 6),
        r_thigh=(36, 0, 4), r_calf=(26, 0, 0),
        l_thigh=(-42, 0, -4), l_calf=(34, 0, 0),
        tail1=(78, -14, 0), tail2=(8, -6, 0),
    ),
    # R 技能「终极统治」：霸气张臂仰天咆哮，巨刃斜举展示完整新月轮廓！
    "r_ult": dict(
        root_t=(0, 2, 0),
        pelvis=(-2, 0, 0),
        chest=(-14, -8, 0),
        head=(-24, 8, 0),
        jaw=(38, 0, 0),
        tongue_scale=(0.74, 0.62, 0.52),
        r_upper=(-88, 18, 48), r_forearm=(-46, 0, 0),
        l_upper=(-68, -28, -48), l_forearm=(-22, 0, 0),
        weapon_r=(-22, 78, -22), weapon_offset=(2, 0, 6),
        r_thigh=(-10, 14, 12), r_calf=(12, 0, 0),
        l_thigh=(-10, -14, -12), l_calf=(12, 0, 0),
        tail1=(58, -14, 0), tail3=(10, -14, 0),
    ),
    # 嘲讽 / 秀肌肉
    "happy": dict(
        pelvis=(2, 10, 0),
        chest=(-8, -14, 0),
        head=(-10, 16, -6),
        jaw=(28, 0, 0),
        tongue_scale=(0.62, 0.50, 0.30),
        r_upper=(-104, 16, 40), r_forearm=(-68, 0, 0),
        l_upper=(-28, -14, -22), l_forearm=(-24, 10, 0),
        weapon_r=(20, 8, 16), weapon_offset=(0, 0, 10),
        r_thigh=(-6, 10, 6), r_calf=(8, 0, 0),
        l_thigh=(4, -10, -6), l_calf=(8, 0, 0),
        tail1=(62, 20, 0), tail3=(10, 16, 0),
    ),
    # 睡觉：微微蜷缩低伏，闭嘴闭眼，巨刃平放在身旁！
    "sleep": dict(
        root_t=(0, -14, 0),
        pelvis=(18, -12, 0),
        chest=(22, 0, 0),
        head=(8, 18, -10),
        jaw=(0, 0, 0),
        tongue_scale=(0.1, 0.1, 0.05),
        r_upper=(24, 14, 12), r_forearm=(-42, 0, 0),
        l_upper=(20, -14, -12), l_forearm=(-38, 0, 0),
        weapon_hand="world",
        weapon_pos=(46, 6, 10),
        weapon_r=(88, -22, 18),
        r_thigh=(-42, 12, 8), r_calf=(54, 0, 0),
        l_thigh=(-42, -12, -8), l_calf=(54, 0, 0),
        tail1=(74, 34, 0), tail2=(6, 26, 0), tail3=(0, 22, 0), tail4=(0, 18, 0),
    ),
    # 被鼠标拎起挣扎：双脚悬空踢蹬、尾巴垂下、巨刃歪斜
    "drag": dict(
        root_r=(0, 0, -4),
        pelvis=(-6, 6, 0),
        chest=(4, -8, 0),
        head=(-8, 12, 6),
        jaw=(24, 0, 0),
        tongue_scale=(0.62, 0.50, 0.30),
        r_upper=(-64, 12, 46), r_forearm=(-32, 0, 0),
        l_upper=(-12, -14, -32), l_forearm=(-42, 0, 0),
        weapon_r=(42, 18, 28), weapon_offset=(0, 0, 8),
        r_thigh=(18, 6, 10), r_calf=(44, 0, 0),
        l_thigh=(-24, -6, -10), l_calf=(26, 0, 0),
        tail1=(14, -8, 0), tail2=(-8, 8, 0), tail3=(-8, -6, 0),
    ),
}


def copy_official_icons() -> None:
    for fn in ("skill_p.png", "skill_q.png", "skill_w.png", "skill_e.png", "skill_r.png", "renekton_circle_0.png"):
        src = OFFICIAL_DIR / fn
        if src.exists():
            shutil.copy2(src, OUT_ICONS / fn)
            print(f"[ICON] {fn}")


def main() -> None:
    copy_official_icons()
    pos, bidx, bw, norm, uv, faces = load_skn(SKN_PATH)
    tex = np.array(Image.open(TEX_PATH).convert("RGBA"), dtype=np.uint8)
    print(f"Loaded official SKN: {len(pos)} verts, {len(faces)} tris, tex {tex.shape}")

    rendered: dict[str, Image.Image] = {}

    # 常规动作与 Q 4 帧回旋
    jobs = [
        ("idle", POSES["idle"], DEFAULT_YAW, DEFAULT_PITCH, 0.0, False, False),
        ("idle2", POSES["idle2"], DEFAULT_YAW, DEFAULT_PITCH, 0.0, False, False),
        ("walk1", POSES["walk1"], DEFAULT_YAW - 6, DEFAULT_PITCH, 0.0, False, False),
        ("walk2", POSES["walk2"], DEFAULT_YAW - 6, DEFAULT_PITCH, 0.0, False, False),
        ("walk3", POSES["walk3"], DEFAULT_YAW - 6, DEFAULT_PITCH, 0.0, False, False),
        ("walk4", POSES["walk4"], DEFAULT_YAW - 6, DEFAULT_PITCH, 0.0, False, False),
        ("w_windup", POSES["w_windup"], DEFAULT_YAW + 6, DEFAULT_PITCH, 0.35, False, False),
        ("w_strike", POSES["w_strike"], DEFAULT_YAW + 6, DEFAULT_PITCH, 0.55, False, False),
        ("w_strike2", POSES["w_strike2"], DEFAULT_YAW + 10, DEFAULT_PITCH, 0.55, False, False),
        ("q_spin", POSES["q_spin_0"], DEFAULT_YAW, 18.0, 0.25, False, False),
        ("q_spin_1", POSES["q_spin_0"], DEFAULT_YAW + 90, 18.0, 0.25, False, False),
        ("q_spin_2", POSES["q_spin_0"], DEFAULT_YAW + 180, 18.0, 0.25, False, False),
        ("q_spin_3", POSES["q_spin_0"], DEFAULT_YAW + 270, 18.0, 0.25, False, False),
        ("e_dash", POSES["e_dash"], -50.0, 12.0, 0.15, False, False),
        ("r_ult", POSES["r_ult"], -22.0, 6.0, 0.65, False, False),
        ("happy", POSES["happy"], -28.0, 10.0, 0.0, False, False),
        ("sleep", POSES["sleep"], -42.0, 18.0, 0.0, True, False),
        ("drag", POSES["drag"], -28.0, 14.0, 0.0, False, True),
    ]

    for name, pose, yaw, pitch, fury_t, sleep_d, center_a in jobs:
        mats = solve_pose_mats(pose)
        vp, np_ = apply_skinning(pos, norm, bidx, bw, mats)
        im, _, _ = rasterize(
            vp, np_, uv, faces, tex,
            yaw_deg=yaw, pitch_deg=pitch,
            ss_size=820, out_size=512,
            fury_tint=fury_t, sleep_dim=sleep_d,
            center_align=center_a,
        )
        out_p = OUT_SPRITES / f"{name}.png"
        im.save(out_p, optimize=True)
        rendered[name] = im
        print(f"[OK] {name} -> {out_p.name}")

    # 生成全姿势质检预览表（深灰棋盘格）
    names = list(rendered.keys())
    cols = 6
    rows = (len(names) + cols - 1) // cols
    cell = 240
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (38, 42, 50, 255))
    draw = ImageDraw.Draw(sheet)
    sq = 20
    for y in range(0, sheet.height, sq):
        for x in range(0, sheet.width, sq):
            if ((x // sq) + (y // sq)) % 2 == 0:
                draw.rectangle([x, y, x + sq, y + sq], fill=(52, 57, 66, 255))
    for i, nm in enumerate(names):
        im = rendered[nm].resize((cell - 16, cell - 16), Image.Resampling.LANCZOS)
        ox = (i % cols) * cell + 8
        oy = (i // cols) * cell + 8
        sheet.alpha_composite(im, (ox, oy))
        draw.rectangle([ox - 8, oy - 8, ox + cell - 8, oy + cell - 8], outline=(224, 178, 86, 150))
        draw.text((ox + 4, oy + 2), nm, fill=(255, 240, 188, 255))
    prev_p = OUT_SPRITES / "_official_preview.png"
    sheet.save(prev_p)
    print(f"Preview saved: {prev_p}")


if __name__ == "__main__":
    main()
