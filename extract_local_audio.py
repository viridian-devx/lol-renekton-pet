# -*- coding: utf-8 -*-
"""
从用户本机正版安装的《英雄联盟》客户端中（严格只读）提取雷克顿原皮语音与技能音效到 assets/audio/。

本脚本不包含、也不分发任何游戏音频资产；所有提取均在用户本机完成。
依赖：pip install zstandard xxhash numpy
外部解码器：vgmstream-cli（可自动从 GitHub 官方 Releases 下载到 assets/.tools/vgmstream/）
"""

from __future__ import annotations

import argparse
import gzip
import json
import struct
import subprocess
import tempfile
import urllib.request
import wave
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Callable

import numpy as np
import xxhash
import zstandard

BASE_DIR = Path(__file__).resolve().parent
AUDIO_OUT = BASE_DIR / "assets" / "audio"
TOOLS_DIR = BASE_DIR / "assets" / ".tools" / "vgmstream"

# Wwise 官方事件名 -> 本地目标文件名（顺序已与国服实机逐句校对）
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

# R 大招 4 句台词 + 1 句经典怒吼，按固定 Wwise 音频 ID 精确映射
R_VO_EXACT_IDS = {
    1070228991: "vo_r_pain.wav",
    1285456261: "vo_r_guts.wav",
    280473964: "vo_r_world.wav",
    872004143: "vo_r_none.wav",
    1229598838: "vo_r_roar.wav",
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
            raise ValueError(f"不支持的 WAD 格式: {wad_path}")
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
    raise ValueError(f"不支持的压缩类型: {typ}")


def parse_r3d2_wpk(data: bytes) -> dict[int, bytes]:
    if data[:4] != b"r3d2":
        raise ValueError("不是 Riot r3d2 WPK 文件")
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


def ensure_vgmstream(log: Callable[[str], None] = print) -> Path:
    exe = TOOLS_DIR / "vgmstream-cli.exe"
    if exe.exists():
        return exe
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    log("正在下载开源音频解码器 vgmstream-cli（GitHub 官方发行版）...")
    ps_cmd = (
        f"$rel = Invoke-RestMethod -Uri 'https://api.github.com/repos/vgmstream/vgmstream/releases/latest' -TimeoutSec 20; "
        f"$a = $rel.assets | Where-Object {{ $_.name -eq 'vgmstream-win64.zip' }} | Select-Object -First 1; "
        f"if (-not $a) {{ throw '未找到 vgmstream-win64.zip' }}; "
        f"$z = Join-Path '{TOOLS_DIR}' 'vgmstream.zip'; "
        f"Invoke-WebRequest -Uri $a.browser_download_url -OutFile $z -UseBasicParsing -TimeoutSec 90; "
        f"Expand-Archive -Path $z -DestinationPath '{TOOLS_DIR}' -Force; "
        f"Remove-Item $z -Force"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
    if res.returncode != 0 or not exe.exists():
        raise RuntimeError(f"下载 vgmstream-cli 失败：{res.stderr or res.stdout}")
    return exe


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


def _download_choose_vo(log: Callable[[str], None] = print) -> bool:
    dst = AUDIO_OUT / "vo_spawn_1.ogg"
    url = "https://game.gtimg.cn/images/lol/act/img/vo/choose/58.ogg"
    try:
        ps = f"Invoke-WebRequest -Uri '{url}' -OutFile '{dst}' -UseBasicParsing -TimeoutSec 20"
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 1000:
            log("已获取登场原声 vo_spawn_1.ogg")
            return True
    except Exception:
        pass
    return False


def extract_all(
    lol_dir: Path,
    vgmstream_path: Path | None = None,
    locale: str = "zh_CN",
    log: Callable[[str], None] = print,
) -> tuple[int, int]:
    champ_dir = lol_dir / "Game" / "DATA" / "FINAL" / "Champions"
    wad_vo = champ_dir / f"Renekton.{locale}.wad.client"
    wad_base = champ_dir / "Renekton.wad.client"
    if not wad_vo.exists() or not wad_base.exists():
        raise FileNotFoundError(f"在 {champ_dir} 中未找到 Renekton.{locale}.wad.client / Renekton.wad.client")

    AUDIO_OUT.mkdir(parents=True, exist_ok=True)
    vgm = vgmstream_path if vgmstream_path and vgmstream_path.exists() else ensure_vgmstream(log=log)

    log("正在只读解析本地客户端语音包...")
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

    # R 大招 5 条精确 ID 提取
    r_ids = resolve_event(fnv1_32("Play_vo_Renekton_RenektonReignOfTheTyrant_cast3D"), *ev_data, valid)
    for wid, dst_name in R_VO_EXACT_IDS.items():
        if wid in wems and decode_and_norm(vgm, wems[wid], AUDIO_OUT / dst_name, 0.90):
            ok_vo += 1
    if not (AUDIO_OUT / "vo_r_pain.wav").exists() and r_ids:
        for wid, dst_name in zip(r_ids, ("vo_r_roar.wav", "vo_r_pain.wav", "vo_r_guts.wav", "vo_r_world.wav", "vo_r_none.wav")):
            if decode_and_norm(vgm, wems[wid], AUDIO_OUT / dst_name, 0.90):
                ok_vo += 1

    if _download_choose_vo(log=log):
        ok_vo += 1
    log(f"已提取原版中配语音：{ok_vo} 条")

    log("正在只读提取实机技能音效...")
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

    # 补充 2 个轻量程序化交互音效 (拖拽与纸屑爆碎)
    if not (AUDIO_OUT / "sfx_drag.wav").exists() or not (AUDIO_OUT / "sfx_shred_pop.wav").exists():
        try:
            import build_audio
            build_audio.build_sfx_ui_only() if hasattr(build_audio, "build_sfx_ui_only") else None
        except Exception:
            pass

    log(f"已提取实机技能音效：{ok_sfx}/{len(SFX_MAP)} 个")
    return ok_vo, ok_sfx


def main() -> None:
    ap = argparse.ArgumentParser(description="Read-only local LoL client Renekton audio extractor")
    ap.add_argument("--lol-dir", required=True, help="本地英雄联盟安装根目录（含 Game\\DATA\\FINAL\\Champions）")
    ap.add_argument("--vgmstream", default="", help="vgmstream-cli.exe 路径（留空自动下载）")
    ap.add_argument("--locale", default="zh_CN", help="语音区域，默认 zh_CN")
    args = ap.parse_args()
    extract_all(Path(args.lol_dir), Path(args.vgmstream) if args.vgmstream else None, locale=args.locale)


if __name__ == "__main__":
    main()
