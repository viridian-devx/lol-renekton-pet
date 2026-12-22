# -*- coding: utf-8 -*-
"""
本地资源准备辅助模块（零第三方版权资产存储在仓库中，全部在用户本机按需准备）：
- 自动扫描本机正版 LOL 客户端
- 按需从 Riot 官方公开 DataDragon CDN 下载 Q/W/E/R/P 技能图标与头像并生成 renekton.ico
- 检测/烘焙用户自行导出的 renekton.glb
- 创建桌面快捷方式
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ANIM_MANIFEST = ASSETS_DIR / "anims" / "manifest.json"
GLB_PATH = ASSETS_DIR / "official" / "renekton.glb"
AUDIO_DIR = ASSETS_DIR / "audio"
ICON_DIR = ASSETS_DIR / "icons"

MODELVIEWER_URL = "https://modelviewer.lol/model-viewer?id=58000"


def has_real_anims() -> bool:
    if not ANIM_MANIFEST.exists():
        return False
    try:
        mf = json.loads(ANIM_MANIFEST.read_text(encoding="utf-8"))
        return mf.get("source") != "procedural_original" and "idle1" in mf.get("anims", {})
    except Exception:
        return False


def has_audio() -> bool:
    if not AUDIO_DIR.exists():
        return False
    has_sfx = any(AUDIO_DIR.glob("sfx_*.wav"))
    has_vo = any(AUDIO_DIR.glob("vo_*.wav")) or any(AUDIO_DIR.glob("vo_*.ogg")) or any(AUDIO_DIR.glob("vo_*.mp3"))
    return has_sfx and has_vo


def has_icons() -> bool:
    return (ICON_DIR / "renekton_circle_0.png").exists() and (ICON_DIR / "skill_w.png").exists()


def find_local_lol_dir() -> Path | None:
    if os.name != "nt":
        return None
    candidates: list[Path] = []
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
        wad = c / "Game" / "DATA" / "FINAL" / "Champions" / "Renekton.wad.client"
        if wad.exists():
            return c
    return None


def download_official_icons(log: Callable[[str], None] = print) -> bool:
    """从 Riot 官方 DataDragon 公开静态接口按需下载图标到本地 assets/icons/。"""
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    log("正在从 Riot 官方 DataDragon 下载技能图标与头像...")
    ps_script = (
        f"$out = '{ICON_DIR}'; "
        f"$v = (Invoke-RestMethod -Uri 'https://ddragon.leagueoflegends.com/api/versions.json' -TimeoutSec 15)[0]; "
        f"$map = @{{ "
        f"  'skill_p.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/passive/Renekton_Passive.png\"; "
        f"  'skill_q.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/spell/RenektonCleave.png\"; "
        f"  'skill_w.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/spell/RenektonPreExecute.png\"; "
        f"  'skill_e.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/spell/RenektonSliceAndDice.png\"; "
        f"  'skill_r.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/spell/RenektonReignOfTheTyrant.png\"; "
        f"  'champ_sq.png' = \"https://ddragon.leagueoflegends.com/cdn/$v/img/champion/Renekton.png\" "
        f"}}; "
        f"foreach ($k in $map.Keys) {{ "
        f"  Invoke-WebRequest -Uri $map[$k] -OutFile (Join-Path $out $k) -UseBasicParsing -TimeoutSec 20 "
        f"}}"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
    if res.returncode != 0:
        log(f"图标下载失败（可稍后重试，不影响运行）：{res.stderr.strip()[:160]}")
        return False

    sq_path = ICON_DIR / "champ_sq.png"
    if sq_path.exists():
        # 裁切为带金边的圆形头像与多尺寸 .ico
        im = Image.open(sq_path).convert("RGBA").resize((128, 128), Image.Resampling.LANCZOS)
        mask = Image.new("L", (128, 128), 0)
        ImageDraw.Draw(mask).ellipse((4, 4, 124, 124), fill=255)
        circle = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        circle.paste(im, (0, 0), mask)
        ImageDraw.Draw(circle).ellipse((3, 3, 124, 124), outline=(218, 174, 82, 255), width=4)
        circle.save(ICON_DIR / "renekton_circle_0.png")
        circle.save(
            ICON_DIR / "renekton.ico",
            format="ICO",
            sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128)],
        )
        sq_path.unlink(missing_ok=True)
    log("官方技能图标与桌面图标已就绪！")
    return True


def create_desktop_shortcut(log: Callable[[str], None] = print) -> bool:
    if os.name != "nt":
        return False
    ico = ICON_DIR / "renekton.ico"
    ico_line = f"$sc.IconLocation = '{ico},0'; " if ico.exists() else ""
    ps = (
        f"$wsh = New-Object -ComObject WScript.Shell; "
        f"$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) '荒漠屠夫·雷克顿桌宠.lnk'; "
        f"$sc = $wsh.CreateShortcut($lnk); "
        f"$sc.TargetPath = \"$env:SystemRoot\\System32\\wscript.exe\"; "
        f"$sc.Arguments = '\"{BASE_DIR}\\start_silent.vbs\"'; "
        f"$sc.WorkingDirectory = '{BASE_DIR}'; "
        f"{ico_line}"
        f"$sc.Description = '荒漠屠夫 · 雷克顿桌面宠物'; "
        f"$sc.Save()"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if res.returncode == 0:
        log("已在桌面创建快捷方式：荒漠屠夫·雷克顿桌宠.lnk")
        return True
    log(f"创建快捷方式失败：{res.stderr.strip()[:120]}")
    return False


def ensure_audio_fallback(with_tts: bool = True, log: Callable[[str], None] = print) -> None:
    import build_audio
    log("正在生成离线程序化技能音效...")
    build_audio.build_sfx()
    if with_tts:
        try:
            import asyncio
            import edge_tts  # noqa: F401
            log("正在生成可选 TTS 语音...")
            asyncio.run(build_audio.build_voices())
        except Exception as exc:
            log(f"跳过在线 TTS 语音（不影响运行）：{exc}")


def bake_glb(glb_path: Path, log: Callable[[str], None] = print) -> None:
    import shutil
    GLB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if glb_path.resolve() != GLB_PATH.resolve():
        shutil.copy2(glb_path, GLB_PATH)
    log(f"正在从 {GLB_PATH.name} 烘焙全部 15 套实机 3D 动画（约 45–60 秒）...")
    proc = subprocess.Popen(
        [sys.executable, "-u", str(BASE_DIR / "bake_glb_animations.py")],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        s = line.strip()
        if s:
            log(s)
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"动画烘焙失败（退出码 {proc.returncode}）")
    if not has_real_anims():
        raise RuntimeError("烘焙完成但未生成有效的 manifest.json")
    log("15 套实机 3D 动画全部烘焙完成！")
