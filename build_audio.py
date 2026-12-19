# -*- coding: utf-8 -*-
"""生成雷克顿桌宠离线音效 (.wav) 与中文配音 (.mp3)。"""

from __future__ import annotations

import asyncio
import math
import os
import wave
from pathlib import Path

import edge_tts
import numpy as np

from quotes import QUOTE_CLIPS

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = BASE_DIR / "assets" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

SR = 44100


def _write_wav(path: Path, samples: np.ndarray) -> None:
    samples = np.clip(samples, -1.0, 1.0)
    pcm = (samples * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _noise(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.uniform(-1.0, 1.0, n).astype(np.float32)


def _moving_avg(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return x
    kernel = np.ones(k, dtype=np.float32) / k
    return np.convolve(x, kernel, mode="same")


def _single_slash(dur: float, f_start: float, f_end: float, seed: int, punch: float = 1.0) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # 锐利金属刀风 (带通噪声模拟)
    raw = _noise(n, seed)
    whoosh = _moving_avg(raw, 3) - _moving_avg(raw, 18)
    env_w = np.sin(np.clip(t / dur, 0, 1) * math.pi) ** 0.7 * np.exp(-t * 5.0)
    # 重击低频冲击波
    freq = f_start * (f_end / f_start) ** (t / dur)
    phase = 2 * math.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) * np.exp(-t * 14.0) * 0.9 * punch
    # 金属叮响泛音
    clink = (
        np.sin(2 * math.pi * 1650 * t) * 0.14
        + np.sin(2 * math.pi * 2420 * t) * 0.09
    ) * np.exp(-t * 28.0)
    return whoosh * env_w * 2.1 * punch + sub + clink


def build_sfx() -> None:
    # W 普通二连斩
    buf = np.zeros(int(SR * 0.56), dtype=np.float32)
    s1 = _single_slash(0.24, 240, 58, 101, punch=0.95)
    s2 = _single_slash(0.26, 290, 52, 102, punch=1.10)
    buf[: len(s1)] += s1
    off = int(SR * 0.17)
    buf[off : off + len(s2)] += s2
    _write_wav(AUDIO_DIR / "sfx_w_slash.wav", buf * 0.78)

    # W 红怒强化三连斩
    buf = np.zeros(int(SR * 0.78), dtype=np.float32)
    for idx, (delay, f0, f1, p) in enumerate([(0.0, 260, 55, 1.0), (0.15, 310, 50, 1.1), (0.31, 380, 38, 1.38)]):
        s = _single_slash(0.29, f0, f1, 200 + idx, punch=p)
        o = int(SR * delay)
        buf[o : o + len(s)] += s
    # 怒气爆震低音尾巴
    t = np.linspace(0, 0.78, len(buf), endpoint=False, dtype=np.float32)
    roar = np.tanh(_moving_avg(_noise(len(buf), 299), 22) * 3.8) * np.exp(-t * 3.4) * 0.42
    _write_wav(AUDIO_DIR / "sfx_w_empowered.wav", (buf + roar) * 0.72)

    # Q 暴君狂击回旋斩
    n = int(SR * 0.46)
    t = np.linspace(0, 0.46, n, endpoint=False, dtype=np.float32)
    nz = _noise(n, 303)
    band = _moving_avg(nz, 4) - _moving_avg(nz, 24)
    env = np.sin(np.pi * t / 0.46) ** 0.85
    sweep = np.sin(2 * math.pi * (140 + 90 * np.sin(math.pi * t / 0.46)) * t) * env * 0.35
    heal = (np.sin(2 * math.pi * 660 * t) * 0.08 + np.sin(2 * math.pi * 990 * t) * 0.06) * np.exp(-np.maximum(t - 0.14, 0) * 9.0) * (t > 0.12)
    _write_wav(AUDIO_DIR / "sfx_q_spin.wav", (band * env * 2.2 + sweep + heal) * 0.8)

    # E 横冲直撞沙暴突进
    n = int(SR * 0.32)
    t = np.linspace(0, 0.32, n, endpoint=False, dtype=np.float32)
    nz = _noise(n, 404)
    wind = _moving_avg(nz, 5) - _moving_avg(nz, 30)
    env = (t / 0.06).clip(0, 1) * np.exp(-t * 6.8)
    _write_wav(AUDIO_DIR / "sfx_e_dash.wav", wind * env * 2.6)

    # R 终极统治咆哮震地
    n = int(SR * 1.15)
    t = np.linspace(0, 1.15, n, endpoint=False, dtype=np.float32)
    sub = np.sin(2 * math.pi * np.cumsum(92 - 48 * (t / 1.15)) / SR) * np.exp(-t * 1.8) * 0.8
    growl = np.tanh(_moving_avg(_noise(n, 505), 26) * 4.5) * (t / 0.08).clip(0, 1) * np.exp(-t * 2.0) * 0.72
    crackle = (_moving_avg(_noise(n, 506), 2) - _moving_avg(_noise(n, 506), 6)) * np.exp(-t * 2.6) * 0.45
    _write_wav(AUDIO_DIR / "sfx_r_ult.wav", (sub + growl + crackle) * 0.72)

    # 红怒50%充能提醒
    n = int(SR * 0.28)
    t = np.linspace(0, 0.28, n, endpoint=False, dtype=np.float32)
    sig = (np.sin(2 * math.pi * 440 * t) + 0.6 * np.sin(2 * math.pi * 660 * t)) * np.exp(-t * 11.0)
    _write_wav(AUDIO_DIR / "sfx_fury_ready.wav", sig * 0.42)

    # 文件碎裂爆音
    n = int(SR * 0.22)
    t = np.linspace(0, 0.22, n, endpoint=False, dtype=np.float32)
    pop = np.sin(2 * math.pi * np.cumsum(320 * np.exp(-t * 18)) / SR) * np.exp(-t * 16) * 0.65
    paper = (_moving_avg(_noise(n, 606), 2) - _moving_avg(_noise(n, 606), 10)) * np.exp(-t * 15) * 1.4
    _write_wav(AUDIO_DIR / "sfx_shred_pop.wav", (pop + paper) * 0.68)

    # 拖拽闷哼
    n = int(SR * 0.16)
    t = np.linspace(0, 0.16, n, endpoint=False, dtype=np.float32)
    thud = np.sin(2 * math.pi * np.cumsum(160 - 70 * (t / 0.16)) / SR) * np.exp(-t * 14) * 0.55
    _write_wav(AUDIO_DIR / "sfx_drag.wav", thud)

    print("SFX generated OK.")


async def _gen_one_voice(clip_id: str, text: str, rate: str, pitch: str, sem: asyncio.Semaphore) -> None:
    out = AUDIO_DIR / f"vo_{clip_id}.mp3"
    async with sem:
        for attempt in range(3):
            try:
                comm = edge_tts.Communicate(
                    text=text,
                    voice="zh-CN-YunjianNeural",
                    rate=rate,
                    pitch=pitch,
                    volume="+15%",
                )
                await comm.save(str(out))
                if out.exists() and out.stat().st_size > 200:
                    return
            except Exception as exc:
                if attempt == 2:
                    print(f"[WARN] Voice {clip_id} failed: {exc}")
                await asyncio.sleep(1.0)


async def build_voices() -> None:
    sem = asyncio.Semaphore(4)
    tasks = []
    for cid, (text, rate, pitch) in QUOTE_CLIPS.items():
        if rate == "hint":
            continue
        tts_rate = rate if rate.endswith("%") else "-2%"
        tts_pitch = pitch if pitch.endswith("Hz") else "-30Hz"
        tasks.append(_gen_one_voice(cid, text, tts_rate, tts_pitch, sem))
    await asyncio.gather(*tasks)
    ok = sum(1 for cid, (_, r, _) in QUOTE_CLIPS.items() if r != "hint" and (AUDIO_DIR / f"vo_{cid}.mp3").exists())
    print(f"Voices generated: {ok}/{len(tasks)}")


def main() -> None:
    build_sfx()
    asyncio.run(build_voices())


if __name__ == "__main__":
    main()
