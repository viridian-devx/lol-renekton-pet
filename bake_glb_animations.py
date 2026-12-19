# -*- coding: utf-8 -*-
"""
解析用户自行准备的 glTF 2.0 骨骼动画模型 (assets/official/renekton.glb)，
按 3/4 俯视角与双线性贴图采样，在本地烘焙多帧透明 PNG 动画序列条到 assets/anims/。
"""

from __future__ import annotations

import io
import json
import math
import struct
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = Path(__file__).resolve().parent
GLB_PATH = BASE_DIR / "assets" / "official" / "renekton.glb"
ANIM_DIR = BASE_DIR / "assets" / "anims"
ANIM_DIR.mkdir(parents=True, exist_ok=True)

_COMP_DTYPE = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
_TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load_glb(path: Path):
    data = path.read_bytes()
    magic, ver, _length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and ver == 2, "Invalid GLB v2 file"
    off = 12
    jlen, jtype = struct.unpack_from("<II", data, off); off += 8
    assert jtype == 0x4E4F534A
    gltf = json.loads(data[off : off + jlen].decode("utf-8"))
    off += jlen
    blen, btype = struct.unpack_from("<II", data, off); off += 8
    assert btype == 0x004E4942
    bin_buf = data[off : off + blen]
    return gltf, bin_buf


def read_accessor(gltf: dict, bin_buf: bytes, idx: int) -> np.ndarray:
    acc = gltf["accessors"][idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    dtype = np.dtype(_COMP_DTYPE[acc["componentType"]])
    n_comp = _TYPE_COUNT[acc["type"]]
    count = acc["count"]
    elem_size = dtype.itemsize * n_comp
    stride = bv.get("byteStride", elem_size)
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)

    if stride == elem_size:
        arr = np.frombuffer(bin_buf, dtype=dtype, count=count * n_comp, offset=base)
        arr = arr.reshape((count, n_comp)).copy()
    else:
        raw = np.frombuffer(bin_buf, dtype=np.uint8, count=count * stride, offset=base)
        raw = raw.reshape((count, stride))[:, :elem_size]
        arr = raw.copy().view(dtype).reshape((count, n_comp))

    if acc["type"] == "MAT4":
        # glTF 列主序 -> NumPy 行主序
        arr = arr.reshape((count, 4, 4)).transpose(0, 2, 1)
    return arr


def quat_to_mat3(q: np.ndarray) -> np.ndarray:
    x, y, z, w = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n > 1e-8:
        x /= n; y /= n; z /= n; w /= n
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ],
        dtype=np.float32,
    )


def slerp(q0: np.ndarray, q1: np.ndarray, u: float) -> np.ndarray:
    q0 = q0.astype(np.float64)
    q1 = q1.astype(np.float64)
    dot = float(np.dot(q0, q1))
    if dot < 0.0:
        q1 = -q1
        dot = -dot
    if dot > 0.9995:
        r = q0 + u * (q1 - q0)
        return (r / np.linalg.norm(r)).astype(np.float32)
    theta_0 = math.acos(min(1.0, max(-1.0, dot)))
    sin_0 = math.sin(theta_0)
    theta = theta_0 * u
    s0 = math.cos(theta) - dot * math.sin(theta) / sin_0
    s1 = math.sin(theta) / sin_0
    r = s0 * q0 + s1 * q1
    return (r / np.linalg.norm(r)).astype(np.float32)


def make_trs(t: np.ndarray, q: np.ndarray, s: np.ndarray) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    r = quat_to_mat3(q)
    m[:3, :3] = r * s[None, :]
    m[:3, 3] = t
    return m


class GlbRig:
    def __init__(self, path: Path) -> None:
        self.gltf, self.bin_buf = load_glb(path)
        g = self.gltf

        # 读取网格 primitive
        prim = g["meshes"][0]["primitives"][0]
        attrs = prim["attributes"]
        self.pos = read_accessor(g, self.bin_buf, attrs["POSITION"]).astype(np.float32)
        self.norm = read_accessor(g, self.bin_buf, attrs["NORMAL"]).astype(np.float32)
        self.uv = read_accessor(g, self.bin_buf, attrs["TEXCOORD_0"]).astype(np.float32)
        self.joints = read_accessor(g, self.bin_buf, attrs["JOINTS_0"]).astype(np.int32)
        self.weights = read_accessor(g, self.bin_buf, attrs["WEIGHTS_0"]).astype(np.float32)
        ws = self.weights.sum(axis=1, keepdims=True)
        self.weights = np.where(ws > 1e-6, self.weights / np.maximum(ws, 1e-6), 0.0)
        self.faces = read_accessor(g, self.bin_buf, prim["indices"]).reshape(-1, 3).astype(np.int32)

        # 内嵌 PNG 贴图
        im_def = g["images"][0]
        bv = g["bufferViews"][im_def["bufferView"]]
        start = bv.get("byteOffset", 0)
        raw_png = self.bin_buf[start : start + bv["byteLength"]]
        self.tex = np.array(Image.open(io.BytesIO(raw_png)).convert("RGBA"), dtype=np.float32)

        # 骨骼与节点层级
        self.nodes = g["nodes"]
        self.n_nodes = len(self.nodes)
        self.parent = [-1] * self.n_nodes
        for pi, nd in enumerate(self.nodes):
            for ci in nd.get("children", []):
                self.parent[ci] = pi
        # 拓扑顺序 (确保父节点在子节点前计算)
        self.topo: list[int] = []
        visited = [False] * self.n_nodes
        def dfs(u: int):
            if visited[u]:
                return
            visited[u] = True
            self.topo.append(u)
            for c in self.nodes[u].get("children", []):
                dfs(c)
        for i in range(self.n_nodes):
            if self.parent[i] == -1:
                dfs(i)

        self.base_t = np.zeros((self.n_nodes, 3), dtype=np.float32)
        self.base_q = np.tile(np.array([0, 0, 0, 1], dtype=np.float32), (self.n_nodes, 1))
        self.base_s = np.ones((self.n_nodes, 3), dtype=np.float32)
        for i, nd in enumerate(self.nodes):
            if "translation" in nd:
                self.base_t[i] = nd["translation"]
            if "rotation" in nd:
                self.base_q[i] = nd["rotation"]
            if "scale" in nd:
                self.base_s[i] = nd["scale"]

        skin = g["skins"][0]
        self.skin_joints = skin["joints"]
        self.ibm = read_accessor(g, self.bin_buf, skin["inverseBindMatrices"]).astype(np.float32)

        # 预解码所有动画通道
        self.anims: dict[str, tuple[float, list[tuple[int, str, str, np.ndarray, np.ndarray]]]] = {}
        for anim in g["animations"]:
            name = anim["name"]
            tracks = []
            dur = 0.0
            for ch in anim["channels"]:
                tgt = ch["target"]
                node_idx = tgt["node"]
                path_name = tgt["path"]
                smp = anim["samplers"][ch["sampler"]]
                times = read_accessor(g, self.bin_buf, smp["input"]).reshape(-1).astype(np.float32)
                vals = read_accessor(g, self.bin_buf, smp["output"]).astype(np.float32)
                interp = smp.get("interpolation", "LINEAR")
                if len(times) > 0:
                    dur = max(dur, float(times[-1]))
                tracks.append((node_idx, path_name, interp, times, vals))
            self.anims[name] = (dur, tracks)

    def eval_skin(self, anim_name: str, time_s: float) -> tuple[np.ndarray, np.ndarray]:
        t_arr = self.base_t.copy()
        q_arr = self.base_q.copy()
        s_arr = self.base_s.copy()

        dur, tracks = self.anims[anim_name]
        t_clamped = max(0.0, min(dur, time_s))
        for node_idx, path_name, interp, times, vals in tracks:
            if len(times) == 0:
                continue
            if len(times) == 1 or t_clamped <= times[0]:
                v = vals[0]
            elif t_clamped >= times[-1]:
                v = vals[-1]
            else:
                i1 = int(np.searchsorted(times, t_clamped, side="right"))
                i0 = i1 - 1
                dt = float(times[i1] - times[i0])
                u = (t_clamped - float(times[i0])) / dt if dt > 1e-7 else 0.0
                if interp == "STEP":
                    v = vals[i0]
                elif path_name == "rotation":
                    v = slerp(vals[i0], vals[i1], u)
                else:
                    v = vals[i0] * (1.0 - u) + vals[i1] * u
            if path_name == "translation":
                t_arr[node_idx] = v
            elif path_name == "rotation":
                q_arr[node_idx] = v
            elif path_name == "scale":
                s_arr[node_idx] = v

        world = np.zeros((self.n_nodes, 4, 4), dtype=np.float32)
        for u in self.topo:
            loc = make_trs(t_arr[u], q_arr[u], s_arr[u])
            p = self.parent[u]
            world[u] = loc if p == -1 else (world[p] @ loc)

        joint_mats = np.zeros((len(self.skin_joints), 4, 4), dtype=np.float32)
        for j, ni in enumerate(self.skin_joints):
            joint_mats[j] = world[ni] @ self.ibm[j]

        n = self.pos.shape[0]
        ph = np.concatenate([self.pos, np.ones((n, 1), dtype=np.float32)], axis=1)
        out_p = np.zeros((n, 3), dtype=np.float32)
        out_n = np.zeros((n, 3), dtype=np.float32)
        for k in range(4):
            ji = self.joints[:, k]
            w = self.weights[:, k : k + 1]
            if (w <= 1e-6).all():
                continue
            mats = joint_mats[ji]
            out_p += np.einsum("nij,nj->ni", mats[:, :3, :], ph) * w
            out_n += np.einsum("nij,nj->ni", mats[:, :3, :3], self.norm) * w
        nl = np.linalg.norm(out_n, axis=1, keepdims=True)
        out_n = out_n / np.maximum(nl, 1e-6)
        return out_p, out_n


def rot_x(deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32)


def rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32)


def rasterize_frame(
    verts: np.ndarray,
    norms: np.ndarray,
    uv: np.ndarray,
    faces: np.ndarray,
    tex: np.ndarray,
    cam_r: np.ndarray,
    center: np.ndarray,
    scale: float,
    ss_size: int = 560,
    out_size: int = 320,
    foot_y: int = 296,
    dim_sleep: bool = False,
) -> Image.Image:
    th, tw, _ = tex.shape
    P = (verts - center) @ cam_r.T
    N = norms @ cam_r.T

    # 固定相机原点与脚底锚点，让角色真实呼吸/腾空/踏步都不乱跳！
    sx_p = P[:, 0] * scale + ss_size * 0.5
    sy_p = -P[:, 1] * scale + ss_size * (foot_y / out_size)
    sz_p = P[:, 2]

    # 接近真实 Summoner's Rift 的明亮柔和光照 + 轻微边缘高光
    l_dir = np.array([-0.32, 0.62, 0.72], dtype=np.float32); l_dir /= np.linalg.norm(l_dir)
    ndotl = np.clip(N @ l_dir, 0.0, 1.0)
    shade_v = 0.94 + 0.24 * ndotl

    img = np.zeros((ss_size, ss_size, 4), dtype=np.float32)
    zbuf = np.full((ss_size, ss_size), -1e9, dtype=np.float32)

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
        fx = np.clip(u * (tw - 1), 0.0, tw - 1.001)
        fy = np.clip(v * (th - 1), 0.0, th - 1.001)
        ix = fx.astype(np.int32)
        iy = fy.astype(np.int32)
        dx = (fx - ix)[:, None]
        dy = (fy - iy)[:, None]
        col = (
            tex[iy, ix] * (1 - dx) * (1 - dy)
            + tex[iy, ix + 1] * dx * (1 - dy)
            + tex[iy + 1, ix] * (1 - dx) * dy
            + tex[iy + 1, ix + 1] * dx * dy
        )
        sh = (l0[upd] * shade_v[i0] + l1[upd] * shade_v[i1] + l2[upd] * shade_v[i2])[:, None]
        rgb = np.clip(col[:, :3] * sh, 0.0, 255.0)
        if dim_sleep:
            rgb *= np.array([0.82, 0.86, 0.94], dtype=np.float32)

        sub_img = img[miny : maxy + 1, minx : maxx + 1]
        sub_img[upd, :3] = rgb
        sub_img[upd, 3] = 255.0

    pil_ss = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA")
    # 细微 1px 清晰轮廓描边，让模型在深浅桌面都像游戏实机一样锐利
    a = pil_ss.split()[3]
    exp = a.filter(ImageFilter.MaxFilter(3))
    outl = Image.new("RGBA", pil_ss.size, (16, 13, 10, 0))
    outl.putalpha(exp)
    comp = Image.new("RGBA", pil_ss.size, (0, 0, 0, 0))
    comp.alpha_composite(outl)
    comp.alpha_composite(pil_ss)
    return comp.resize((out_size, out_size), Image.Resampling.LANCZOS)


def main() -> None:
    t0 = time.perf_counter()
    rig = GlbRig(GLB_PATH)
    print(f"Loaded GLB: {len(rig.pos)} verts, {len(rig.faces)} tris, {len(rig.anims)} anims")

    # 真实 Summoner's Rift 3/4 俯视视角：pitch=26°, yaw=-36°！
    YAW_LEFT = -36.0
    PITCH = 26.0
    cam_r = rot_x(PITCH) @ rot_y(YAW_LEFT)

    vp0, _ = rig.eval_skin("Idle1", 0.0)
    p0 = vp0 @ cam_r.T
    cx = float((vp0[:, 0].min() + vp0[:, 0].max()) * 0.5)
    cz = float((vp0[:, 2].min() + vp0[:, 2].max()) * 0.5)
    cy_foot = float(vp0[:, 1].min())
    center = np.array([cx, cy_foot, cz], dtype=np.float32)

    ss_size = 560
    out_size = 360
    foot_y = 264
    idle_span = max(float(p0[:, 0].max() - p0[:, 0].min()), float(p0[:, 1].max() - p0[:, 1].min()))
    # 留足 4 向余量，确保 Q 跃斩、E 突进、W 挥巨刃、R 举刀仰天咆哮零裁切！
    scale = (ss_size * 0.41) / max(idle_span, 1.0)
    print(f"Unified center={center.round(1)} idle_span={idle_span:.1f} scale={scale:.3f}")

    # 每个动作要导出的真实游戏帧数与播放时长 (秒)
    specs = [
        ("idle1", "Idle1", 18, True, False),
        ("idle2", "Idle2", 14, True, False),
        ("run", "Run", 12, True, False),
        ("attack1", "Attack1", 12, False, False),
        ("spell1_q", "Spell1", 14, False, False),
        ("spell2_w", "Spell2", 18, False, False),
        ("spell2b_w_emp", "Spell2b", 22, False, False),
        ("spell3_e", "Spell3", 12, False, False),
        ("spell4_r", "Spell4", 16, False, False),
        ("taunt", "Taunt", 18, False, False),
        ("laugh", "Laugh", 14, False, False),
        ("dance", "Dance", 20, True, False),
        ("joke", "Joke", 16, False, False),
        ("death_pose", "Death", 1, False, True),
        ("drag_pose", "Crit", 1, False, False),
    ]

    manifest = {
        "frame_size": out_size,
        "foot_y": foot_y,
        "anims": {},
    }

    preview_rows = []
    for out_name, glb_name, n_frames, loop, dim_slp in specs:
        dur = rig.anims[glb_name][0]
        strip = Image.new("RGBA", (out_size * n_frames, out_size), (0, 0, 0, 0))
        frames_for_prev = []
        clipped = 0
        for fi in range(n_frames):
            if out_name == "death_pose":
                t_s = dur * 0.98
            elif out_name == "drag_pose":
                t_s = dur * 0.25
            elif loop:
                t_s = (fi / n_frames) * dur
            else:
                t_s = (fi / max(1, n_frames - 1)) * dur
            vp, vn = rig.eval_skin(glb_name, t_s)
            # 对个别有明显水平/垂直位移动画 (Q跃斩/E前突) 把脚底/重心温和拉回画布中心，防止飞出边界！
            f_center = center
            if out_name in ("spell1_q", "spell3_e", "spell2_w", "spell2b_w_emp", "taunt", "joke", "dance", "laugh", "attack1"):
                cur_c = (vp.min(axis=0) + vp.max(axis=0)) * 0.5
                f_center = np.array([
                    center[0] * 0.25 + cur_c[0] * 0.75,
                    center[1] * 0.65 + float(vp[:, 1].min()) * 0.35,
                    center[2] * 0.25 + cur_c[2] * 0.75,
                ], dtype=np.float32)
            im = rasterize_frame(
                vp, vn, rig.uv, rig.faces, rig.tex,
                cam_r, f_center, scale,
                ss_size=ss_size, out_size=out_size, foot_y=foot_y,
                dim_sleep=dim_slp,
            )
            a_np = np.array(im)[:, :, 3]
            if (a_np[0, :] > 20).any() or (a_np[-1, :] > 20).any() or (a_np[:, 0] > 20).any() or (a_np[:, -1] > 20).any():
                clipped += 1
            strip.alpha_composite(im, (fi * out_size, 0))
            if fi in {0, n_frames // 3, (2 * n_frames) // 3, n_frames - 1}:
                frames_for_prev.append(im)

        out_p = ANIM_DIR / f"{out_name}.png"
        strip.save(out_p, optimize=True)
        manifest["anims"][out_name] = {
            "file": f"{out_name}.png",
            "frames": n_frames,
            "duration": round(dur, 4),
            "loop": loop,
        }
        print(f"[OK] {out_name:14s} ({glb_name:8s}) frames={n_frames:2d} dur={dur:.2f}s clipped={clipped} -> {out_p.stat().st_size//1024}KB")
        if out_name in ("idle1", "run", "spell1_q", "spell2_w", "spell2b_w_emp", "spell3_e", "spell4_r", "taunt", "death_pose"):
            preview_rows.append((out_name, frames_for_prev))

    # 额外输出单张 idle.png 供托盘/兼容引用
    idle_strip = Image.open(ANIM_DIR / "idle1.png")
    idle_strip.crop((0, 0, out_size, out_size)).save(BASE_DIR / "assets" / "sprites" / "idle.png")

    (ANIM_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # 保存质检拼图：每行展示一个官方真实动画的 4 个关键帧！
    cell = 190
    sheet = Image.new("RGBA", (cell * 4, cell * len(preview_rows)), (36, 40, 48, 255))
    draw = ImageDraw.Draw(sheet)
    for r, (nm, frms) in enumerate(preview_rows):
        for c, fim in enumerate(frms[:4]):
            thumb = fim.resize((cell, cell), Image.Resampling.LANCZOS)
            sheet.alpha_composite(thumb, (c * cell, r * cell))
            draw.rectangle([c * cell, r * cell, (c + 1) * cell, (r + 1) * cell], outline=(218, 174, 84, 90))
        draw.text((8, r * cell + 6), nm, fill=(255, 232, 148, 255))
    prev_p = ANIM_DIR / "_ingame_preview.png"
    sheet.save(prev_p)
    print(f"ALL DONE in {time.perf_counter() - t0:.1f}s! Preview -> {prev_p}")


if __name__ == "__main__":
    main()
