# -*- coding: utf-8 -*-
"""
开箱即用资源初始化脚本：
1. 若已有 assets/anims/manifest.json 则保留（除非传入 --force-procedural）。
2. 若检测到 assets/official/renekton.glb 则自动调用 bake_glb_animations.py 烘焙官方动画。
3. 否则自动调用 generate_placeholder_pet.py 生成 100% 原创沙漠鳄鱼战士动画（零版权依赖，开箱即用！）。
4. 音频：若 assets/audio/ 为空，则自动生成程序化 WAV 音效，并尝试可选 edge-tts 离线语音。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ANIM_MANIFEST = ASSETS_DIR / "anims" / "manifest.json"
GLB_PATH = ASSETS_DIR / "official" / "renekton.glb"
AUDIO_DIR = ASSETS_DIR / "audio"


def find_local_lol_dir() -> Path | None:
    """扫描 Windows 常见路径检测本机是否安装了《英雄联盟》客户端。"""
    if os.name != "nt":
        return None
    candidates = []
    for letter in "CDEFGH":
        root = Path(f"{letter}:\\")
        if not root.exists():
            continue
        for rel in (
            r"WeGameApps\英雄联盟",
            r"WeGameApps\rail_apps\英雄联盟(26)",
            r"Program Files\Tencent\英雄联盟",
            r"Program Files (x86)\Tencent\英雄联盟",
            r"Riot Games\League of Legends",
            r"英雄联盟",
            r"League of Legends",
        ):
            candidates.append(root / rel)
    for c in candidates:
        wad_dir = c / "Game" / "DATA" / "FINAL" / "Champions"
        if (wad_dir / "Renekton.wad.client").exists():
            return c
    return None


def ensure_audio(with_tts: bool = True) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    has_sfx = any(AUDIO_DIR.glob("sfx_*.wav"))
    has_vo = any(AUDIO_DIR.glob("vo_*.wav")) or any(AUDIO_DIR.glob("vo_*.ogg")) or any(AUDIO_DIR.glob("vo_*.mp3"))
    if has_sfx and has_vo:
        return

    # 首先确保纯离线 numpy 程序化 WAV 音效一定生成成功
    import build_audio

    if not has_sfx:
        try:
            build_audio.build_sfx()
        except Exception as exc:
            print(f"[WARN] 音效生成跳过: {exc}")

    # 可选：若安装了 edge-tts 且允许联网，则生成离线合成中文语音
    if with_tts and not has_vo:
        try:
            import asyncio
            import edge_tts  # noqa: F401
            asyncio.run(build_audio.build_voices())
        except Exception as exc:
            print(f"[INFO] 跳过在线 TTS 语音生成（不影响运行）: {exc}")


def ensure_minimum_assets(with_tts: bool = True, force_procedural: bool = False) -> None:
    if force_procedural or not ANIM_MANIFEST.exists():
        if not force_procedural and GLB_PATH.exists():
            print("[SETUP] 检测到 assets/official/renekton.glb，正在本地烘焙 3D 动画...")
            subprocess.run([sys.executable, str(BASE_DIR / "bake_glb_animations.py")], check=True)
        else:
            print("[SETUP] 正在生成开箱即用的原创沙漠鳄鱼战士动画...")
            import generate_placeholder_pet
            generate_placeholder_pet.generate_all()

    ensure_audio(with_tts=with_tts)


def main() -> None:
    ap = argparse.ArgumentParser(description="Initialize desktop pet local assets")
    ap.add_argument("--no-tts", action="store_true", help="跳过可选 edge-tts 语音生成")
    ap.add_argument("--force-procedural", action="store_true", help="强制重建原创程序化动画")
    ap.add_argument("--check-lol", action="store_true", help="检测本机是否安装英雄联盟客户端")
    args = ap.parse_args()

    ensure_minimum_assets(with_tts=not args.no_tts, force_procedural=args.force_procedural)
    if args.check_lol:
        found = find_local_lol_dir()
        if found:
            print(f"[TIP] 检测到本机客户端：{found}")
            print("      如需原版中配与技能音效，可在桌宠右键菜单 ->「资源与导入」或运行 extract_local_audio.py 一键提取。")
        else:
            print("[INFO] 未检测到本机 LOL 客户端，当前已使用可开箱运行的原创资源。")


if __name__ == "__main__":
    main()
