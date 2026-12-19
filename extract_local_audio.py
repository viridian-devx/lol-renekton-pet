# -*- coding: utf-8 -*-
"""
可选工具：从用户本机已安装的《英雄联盟》客户端中（严格只读）提取雷克顿语音与技能音效到本地 assets/audio/。

本脚本不包含、也不分发任何游戏音频资产；所有提取仅在用户本机完成。
依赖：pip install zstandard xxhash numpy
外部解码器：vgmstream-cli（https://github.com/vgmstream/vgmstream/releases）

用法示例：
  python extract_local_audio.py --lol-dir "D:\\WeGameApps\\英雄联盟" --vgmstream "C:\\tools\\vgmstream-cli.exe"
"""

from __future__ import annotations

import argparse
import gzip
import struct
import subprocess
import tempfile
import wave
from collections import defaultdict
from pathlib import Path

import numpy as np
import xxhash
import zstandard

BASE_DIR = Path(__file__).resolve().parent
AUDIO_OUT = BASE_DIR / "assets" / "audio"

# Wwise 官方事件名 -> (本地目标文件名, 取第几条)
VO_MAP = {
    "Play_vo_Renekton_Attack2DGeneral": [
        "vo_atk_pieces.wav", "vo_atk_bathe.wav", "vo_atk_jaws.wav",
        "vo_atk_meat.wav", "vo_atk_cut.wav", "vo_atk_pain.wav", "vo_atk_carnage.wav",
    ],
    "Play_vo_Renekton_Move2DStandard": [
        "vo_mv_chaos.wav", "vo_mv_stop.wav", "vo_mv_nasus.wav",
        "vo_mv_block.wav", "vo_mv_havoc.wav", "vo_mv_brutal.wav",
        "vo_mv_destroy.wav", "vo_mv_endless.wav", "vo_mv_retreat.wav",
    ],
    "Play_vo_Renekton_Move2DFirst": [
        "vo_fst_pain.wav", "vo_fst_tear.wav", "vo_fst_start.wav",
        "vo_fst_suffer.wav", "vo_fst_slaughter.wav",
    ],
    "Play_vo_Renekton_FirstEncounter3DNasus": ["vo_nasus_lock.wav", "vo_nasus_traitor.wav"],
    "Play_vo_Renekton_Taunt3DGeneral": ["vo_taunt_1.wav"],
    "Play_vo_Renekton_Joke3DGeneral": ["vo_joke_1.wav"],
    "Play_vo_Renekton_Kill3DPenta": ["vo_penta_1.wav"],
    "Play_vo_Renekton_Laugh3DGeneral": ["vo_laugh_1.wav", "vo_laugh_2.wav"],
    "Play_vo_Renekton_RenektonCleave_cast3D": ["vo_q_roar_1.wav", "vo_q_roar_2.wav"],
    "Play_vo_Renekton_RenektonSliceAndDice_cast3D": ["vo_e_roar_1.wav", "vo_e_roar_2.wav"],
}

SFX_MAP = {
    "Play_sfx_Renekton_RenektonCleave_OnCast": "sfx_q_spin.wav",
    "Play_sfx_Renekton_RenektonExecute_OnCast": "sfx_w_slash.wav",
    "Play_sfx_Renekton_RenektonSuperExecute_OnCast": "sfx_w_empowered.wav",
    "Play_sfx_Renekton_RenektonExecute_OnHit": "sfx_w_hit.wav",
    "Play_sfx_Renekton_RenektonSliceAndDice_OnCast": "sfx_e_dash.wav",
    "Play_sfx_Renekton_RenektonReignOfTheTyrant_OnCast": "sfx_r_ult.wav",
    "Play_sfx_Renekton_RenektonRageReady_OnBuffActivate": "sfx_fury_ready.wav",
}


def fnv1_32(s: str) -> int:
    h = 2166136261
    for b in s.lower().encode("ascii"):
        h = ((h * 16777619) ^ b) & 0xFFFFFFFF
    return h


def read_wad_entries(wad_path: Path) -> dict[int, tuple[int, int, int, int]]:
    with wad_path.open("rb") as f:
        hdr = f.read(4)
        if hdr[:2] != b"RW" or hdr[2] != 3:
            raise ValueError(f"Unsupported WAD format: {wad_path}")
        f.seek(268)
        (cnt,) = struct.unpack("<I", f.read(4))
        out = {}
        for _ in range(cnt):
            rec = f.read(32)
            h, off, csz, usz, typ, _dup = struct.unpack_from("<QIIIBB", rec, 0)
            out[h] = (off, csz, usz, typ)
    return out


def extract_wad_file(wad_path: Path, entry: tuple[int, int, int, int]) -> bytes:
    off, csz, usz, typ = entry
    with wad_path.open("rb") as f:
        f.seek(off)
        raw = f.read(csz)
    if typ == 0:
        return raw
    if typ == 3:
        return zstandard.ZstdDecompressor().decompress(raw, max_output_size=max(usz, 1024 * 1024))
    if typ == 1:
        return gzip.decompress(raw)
    raise ValueError(f"Unsupported WAD compression type: {typ}")


def parse_r3d2_wpk(data: bytes) -> dict[int, bytes]:
    if data[:4] != b"r3d2":
        raise ValueError("Not a Riot r3d2 WPK archive")
    _ver, count = struct.unpack_from("<II", data, 4)
    offsets = struct.unpack_from(f"<{count}I", data, 12)
    wems = {}
    for entry_off in offsets:
        if entry_off == 0:
            continue
        f_off, f_sz, name_len = struct.unpack_from("<III", data, entry_off)
        name = data[entry_off + 12 : entry_off + 12 + name_len * 2].decode("utf-16-le", errors="ignore").rstrip("\x00")
        stem = Path(name).stem
        if stem.isdigit():
            wems[int(stem)] = data[f_off : f_off + f_sz]
    return wems


def parse_bnk_sections(data: bytes) -> dict[bytes, bytes]:
    secs = {}
    pos = 0
    while pos + 8 <= len(data):
        tag = data[pos : pos + 4]
        (sz,) = struct.unpack_from("<I", data, pos + 4)
        secs[tag] = data[pos + 8 : pos + 8 + sz]
        pos += 8 + sz
    return secs


def parse_bnk_didx(secs: dict[bytes, bytes]) -> dict[int, bytes]:
    if b"DIDX" not in secs or b"DATA" not in secs:
        return {}
    didx, blob = secs[b"DIDX"], secs[b"DATA"]
    out = {}
    for off in range(0, len(didx), 12):
        sid, foff, fsz = struct.unpack_from("<III", didx, off)
        out[sid] = blob[foff : foff + fsz]
    return out


def parse_hirc(hirc: bytes):
    (num_objs,) = struct.unpack_from("<I", hirc, 0)
    pos = 4
    objs = []
    for _ in range(num_objs):
        if pos + 9 > len(hirc):
            break
        typ = hirc[pos]
        sz, oid = struct.unpack_from("<II", hirc, pos + 1)
        objs.append((typ, oid, hirc[pos + 9 : pos + 5 + sz]))
        pos += 5 + sz
    all_ids = {oid for _t, oid, _b in objs}
    type_by_id = {oid: t for t, oid, _b in objs}
    events, actions, s2w, children = {}, {}, {}, defaultdict(list)
    for typ, oid, body in objs:
        if typ == 4 and body:
            cnt = body[0]
            if len(body) == 1 + 4 * cnt:
                events[oid] = list(struct.unpack_from(f"<{cnt}I", body, 1))
            elif len(body) >= 4:
                (cnt4,) = struct.unpack_from("<I", body, 0)
                if len(body) == 4 + 4 * cnt4:
                    events[oid] = list(struct.unpack_from(f"<{cnt4}I", body, 4))
        elif typ == 3 and len(body) >= 6:
            atype, id_ext = struct.unpack_from("<HI", body, 0)
            if (atype & 0xFF00) == 0x0400 and id_ext in all_ids:
                actions[oid] = id_ext
        elif typ == 2 and len(body) >= 13:
            _plug, _st, src_id = struct.unpack_from("<IBI", body, 0)
            s2w[oid] = src_id
    for typ, oid, body in objs:
        if typ in (5, 6, 9, 7):
            seen = set()
            for off in range(0, len(body) - 3):
                (val,) = struct.unpack_from("<I", body, off)
                if val in all_ids and val != oid and type_by_id.get(val) in (2, 5, 6, 9) and val not in seen:
                    seen.add(val)
                    children[oid].append(val)
    return events, children, s2w, actions, type_by_id


def resolve_event(ev_hash: int, events, children, s2w, actions, type_by_id, valid: set[int]) -> list[int]:
    if ev_hash not in events:
        return []
    out, visited = [], set()
    stack = [actions[a] for a in events[ev_hash] if a in actions]
    while stack:
        cur = stack.pop(0)
        if cur in visited:
            continue
        visited.add(cur)
        if type_by_id.get(cur) == 2:
            wid = s2w.get(cur)
            if wid in valid and wid not in out:
                out.append(wid)
        else:
            for ch in children.get(cur, []):
                if ch not in visited:
                    stack.append(ch)
    return out


def decode_and_norm(vgmstream: Path, wem_bytes: bytes, dst_wav: Path, peak_target: float) -> bool:
    with tempfile.TemporaryDirectory() as td:
        wp = Path(td) / "in.wem"
        op = Path(td) / "out.wav"
        wp.write_bytes(wem_bytes)
        r = subprocess.run([str(vgmstream), "-o", str(op), str(wp)], capture_output=True)
        if r.returncode != 0 or not op.exists():
            return False
        with wave.open(str(op), "rb") as wf:
            ch, sw, sr = wf.getnchannels(), wf.getsampwidth(), wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if sw == 2:
            x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            pk = float(np.max(np.abs(x))) if len(x) else 0.0
            if pk > 0.01:
                x = np.clip(x * min(peak_target / pk, 2.2), -1.0, 1.0)
            raw = (x * 32767.0).astype(np.int16).tobytes()
        with wave.open(str(dst_wav), "wb") as wf:
            wf.setnchannels(ch)
            wf.setsampwidth(sw)
            wf.setframerate(sr)
            wf.writeframes(raw)
        return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Read-only local LoL client Renekton audio extractor")
    ap.add_argument("--lol-dir", required=True, help="本地英雄联盟安装根目录（含 Game\\DATA\\FINAL\\Champions）")
    ap.add_argument("--vgmstream", required=True, help="vgmstream-cli.exe 路径")
    ap.add_argument("--locale", default="zh_CN", help="语音区域，默认 zh_CN")
    args = ap.parse_args()

    vgm = Path(args.vgmstream)
    champ_dir = Path(args.lol_dir) / "Game" / "DATA" / "FINAL" / "Champions"
    wad_vo = champ_dir / f"Renekton.{args.locale}.wad.client"
    wad_base = champ_dir / "Renekton.wad.client"
    AUDIO_OUT.mkdir(parents=True, exist_ok=True)

    # 提取 VO
    vo_entries = read_wad_entries(wad_vo)
    wpk_h = xxhash.xxh64(b"assets/sounds/wwise2016/vo/en_us/characters/renekton/skins/base/renekton_base_vo_audio.wpk", seed=0).intdigest()
    ev_h = xxhash.xxh64(b"assets/sounds/wwise2016/vo/en_us/characters/renekton/skins/base/renekton_base_vo_events.bnk", seed=0).intdigest()
    wems = parse_r3d2_wpk(extract_wad_file(wad_vo, vo_entries[wpk_h]))
    ev_secs = parse_bnk_sections(extract_wad_file(wad_vo, vo_entries[ev_h]))
    ev_data = parse_hirc(ev_secs[b"HIRC"])
    valid = set(wems.keys())

    ok_vo = 0
    for ev_name, targets in VO_MAP.items():
        ids = resolve_event(fnv1_32(ev_name), *ev_data, valid)
        for wid, dst_name in zip(ids, targets):
            if decode_and_norm(vgm, wems[wid], AUDIO_OUT / dst_name, 0.90):
                ok_vo += 1
    print(f"VO extracted: {ok_vo} clips (note: R ult lines vary in hash order; check durations if mapping r_pain/r_guts/r_world/r_none/r_roar)")

    # 提取 SFX
    sfx_entries = read_wad_entries(wad_base)
    s_au_h = xxhash.xxh64(b"assets/sounds/wwise2016/sfx/characters/renekton/skins/base/renekton_base_sfx_audio.bnk", seed=0).intdigest()
    s_ev_h = xxhash.xxh64(b"assets/sounds/wwise2016/sfx/characters/renekton/skins/base/renekton_base_sfx_events.bnk", seed=0).intdigest()
    s_au_s = parse_bnk_sections(extract_wad_file(wad_base, sfx_entries[s_au_h]))
    s_ev_s = parse_bnk_sections(extract_wad_file(wad_base, sfx_entries[s_ev_h]))
    s_wems = parse_bnk_didx(s_au_s)
    e1, c1, sw1, a1, t1 = parse_hirc(s_ev_s[b"HIRC"])
    if b"HIRC" in s_au_s:
        e2, c2, sw2, a2, t2 = parse_hirc(s_au_s[b"HIRC"])
        e1.update(e2); c1.update(c2); sw1.update(sw2); a1.update(a2); t1.update(t2)
    s_valid = set(s_wems.keys())
    ok_sfx = 0
    for ev_name, dst_name in SFX_MAP.items():
        ids = resolve_event(fnv1_32(ev_name), e1, c1, sw1, a1, t1, s_valid)
        if ids and decode_and_norm(vgm, s_wems[ids[0]], AUDIO_OUT / dst_name, 0.74):
            ok_sfx += 1
    print(f"SFX extracted: {ok_sfx}/{len(SFX_MAP)}")


if __name__ == "__main__":
    main()
