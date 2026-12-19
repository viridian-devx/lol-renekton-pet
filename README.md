# 荒漠屠夫主题桌面宠物框架（Python + PyQt6）

> **版权与合规声明**：本仓库**仅包含原创 Python 源代码与本地资源构建脚本**，**不包含、不分发**任何《英雄联盟》/ 雷克顿的 3D 模型、贴图、原画、技能图标、音效或中文配音文件。所有第三方游戏商标、角色形象与资产版权均归 **Riot Games, Inc.** 及其授权方所有；本项目为非商业开源学习工具，未获 Riot Games 或腾讯背书或赞助。请使用者仅从合法途径在本地自行准备所需资源，切勿用于商业用途。

一款基于 **Python + PyQt6** 的 Windows 透明置顶桌面宠物框架，支持多帧骨骼动画精灵条播放、怒气系统、台词气泡、语音/音效，以及 **拖拽文件触发 W「冷酷捕猎」连斩并安全移至 Windows 回收站**。

## ✨ 功能特性

- **多帧透明动画状态机**：从本地 `assets/anims/manifest.json` 读取精灵条，支持待机（`idle1/idle2`）、奔跑巡逻（`run`）、普攻（`attack1`）、Q/W/红怒W/E/R 技能、嘲讽/跳舞/大笑/讲笑话、睡觉与拎起挣扎等状态。
- **拖拽文件用 W「冷酷捕猎」摧毁**：
  - 支持一次拖入单个或多个文件 / 文件夹。
  - **默认安全模式**：通过 Windows 原生 `SHFileOperationW` 将目标移至 **Windows 回收站**（可随时还原），默认开启**确认弹窗**与**系统/根目录保护**。
  - 怒气 `< 50` 触发二连斩（`spell2_w`）并回复 `+15` 怒气；怒气 `>= 50` 消耗 `50` 怒气触发强化三连重斩（`spell2b_w_emp`）+ 红色双重 X 刀光 + 震屏 + 碎纸屑爆裂。
- **R「终极统治」与 60 FPS 特效**：体型放大 1.28 倍、暗金沙暴旋涡与电弧环绕持续回怒；内置水平旋风刀光、治疗十字、眩晕星环、飘字伤害、怒气条与暗金风格台词气泡。
- **优雅降级**：若未放置可选图标或语音文件，程序仍可正常运行（菜单自动回退纯文字，托盘自动截取 `idle1` 首帧作为图标）。

## 🖥️ 环境要求

- **操作系统**：Windows 10 / 11（回收站删除依赖 Windows 原生接口）
- **Python**：3.10+（推荐 3.11）

## 🚀 快速开始（仅源码仓库）

### 1. 克隆并安装依赖

```powershell
git clone https://github.com/Eric-gui-1/lol-renekton-pet.git
cd lol-renekton-pet
pip install -r requirements.txt
```

### 2. 在本地自行准备动画与音频资源

由于本仓库不分发游戏资源，你需要先在本地生成 `assets/` 目录内容（已加入 `.gitignore`，不会被提交到 Git）：

#### (1) 准备动画帧 `assets/anims/`
- 将你自行合法准备的 glTF 2.0 骨骼动画模型放到 `assets/official/renekton.glb`（需包含 `Idle1`/`Idle2`/`Run`/`Attack1`/`Spell1`/`Spell2`/`Spell2b`/`Spell3`/`Spell4`/`Taunt`/`Laugh`/`Dance`/`Joke`/`Death`/`Crit` 等动画轨道）。
- 运行烘焙脚本在本地生成多帧透明 PNG 精灵条与 `manifest.json`：
  ```powershell
  python bake_glb_animations.py
  ```
- 如果你使用自定义角色 PNG 精灵条，只需按 `assets/anims/manifest.json` 的格式提供至少一个 `idle1` 条即可直接运行。

#### (2) 准备音效与语音 `assets/audio/`（二选一）
- **方案 A：离线程序化音效 + 合成语音（无需游戏客户端）**
  ```powershell
  pip install edge-tts
  python build_audio.py
  ```
- **方案 B：从你自己本机正版安装的《英雄联盟》客户端只读提取**
  ```powershell
  pip install zstandard xxhash
  # 需自行下载 vgmstream-cli（https://github.com/vgmstream/vgmstream/releases）
  python extract_local_audio.py --lol-dir "你的英雄联盟安装路径" --vgmstream "vgmstream-cli.exe 路径"
  ```
  > 程序会按 `.ogg` → `.wav` → `.mp3` 优先级自动读取 `assets/audio/vo_<id>.*`；也可使用开源工具 [`Virace/lol-audio-unpack`](https://github.com/Virace/lol-audio-unpack) 自行提取后放入对应文件名。

#### (3) 可选图标 `assets/icons/`
- 如需右键菜单与托盘显示图标，可在本地自行放入 `skill_p.png`、`skill_q.png`、`skill_w.png`、`skill_e.png`、`skill_r.png`、`renekton_circle_0.png`（及可选 `renekton.ico`）；缺失时程序自动回退。

### 3. 启动桌宠

- **无黑框静默启动（推荐）**：双击 `start_silent.vbs`
- **带控制台启动（查看日志）**：双击 `start_renekton.bat`，或运行：
  ```powershell
  python main.py
  ```

### 4. 可选：创建桌面快捷方式

```powershell
$proj = (Get-Location).Path
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) "雷克顿桌宠.lnk"))
$sc.TargetPath = "$env:SystemRoot\System32\wscript.exe"
$sc.Arguments = "`"$proj\start_silent.vbs`""
$sc.WorkingDirectory = $proj
$ico = "$proj\assets\icons\renekton.ico"
if (Test-Path $ico) { $sc.IconLocation = "$ico,0" }
$sc.Save()
```

## 🎮 操作说明

| 操作 | 效果 |
| --- | --- |
| **拖入文件 / 文件夹** | 触发 W「冷酷捕猎」摧毁目标（默认弹确认框并移至回收站） |
| **左键单击** | 互动普攻 +6 怒气（睡觉时唤醒） |
| **左键按住拖拽** | 拎起并随移动摇摆，可放到屏幕任意位置 |
| **左键双击** | 随机释放 Q / W / E / R 技能 |
| **右键点击** | 打开暗金菜单（技能、表情、文件删除模式、拉满红怒、大小、音量、置顶、自动巡逻、退出） |
| **系统托盘** | 召唤回右下角、选择文件摧毁、触发 R 技能、退出 |

### 文件摧毁安全机制

- **安全模式（默认）**：仅调用 Windows `SHFileOperationW` 移至回收站，可随时还原。
- **永久粉碎模式**：需在右键菜单显式切换，且每次执行均强制弹出二次确认框。
- **根目录保护**：内置拒绝删除盘符根目录、`Windows`、`Program Files` 及用户主目录。

## 📁 仓库结构

```text
lol-renekton-pet/
├── main.py                      # 启动入口（单实例保护）
├── pet_window.py                # 透明主窗口、状态机、动画播放、拖放与右键菜单
├── vfx.py                       # 60 FPS QPainter 特效系统
├── file_destroyer.py            # Windows 回收站安全删除与危险路径保护
├── quotes.py                    # 台词文本与动作分类映射表（可自由替换）
├── bake_glb_animations.py       # 本地 glTF 2.0 (.glb) 动画烘焙脚本
├── extract_local_audio.py       # 本地客户端只读音频提取脚本（可选）
├── build_audio.py               # 程序化音效与 TTS 语音生成脚本（可选）
├── render_official_renekton.py  # 备用 SKN 摆姿渲染脚本（可选）
├── build_sprites.py             # 备用白底抠图脚本（可选）
├── start_silent.vbs             # 无控制台静默启动
├── start_renekton.bat           # 带控制台启动
├── requirements.txt             # Python 依赖清单
├── .gitignore                   # 忽略全部本地资源 assets/ 与缓存
└── LICENSE                      # MIT 协议（仅限本仓库原创源代码）
```

## ❓ 常见问题

1. **提示 `未找到实机动画清单：assets\anims\manifest.json`？**
   - 本仓库不含游戏资源，请先按上文「快速开始 → 2. 在本地自行准备动画与音频资源」生成 `assets/anims/`。
2. **双击 `start_silent.vbs` 没反应？**
   - 双击 `start_renekton.bat` 查看具体报错；确认已运行 `pip install -r requirements.txt` 且 `pythonw.exe` 在 `PATH` 中。
3. **没有声音？**
   - 确认已按方案 A 或方案 B 在本地生成 `assets/audio/`，并检查右键菜单「语音与音效」与音量滑块。
4. **想换成自己原创角色？**
   - 只需按 `manifest.json` 格式替换 `assets/anims/` 中的 PNG 精灵条并编辑 `quotes.py` 中的台词即可！

## 📄 开源协议

本仓库原创源代码遵循 [MIT License](LICENSE)。该协议**仅适用于源代码本身**，不包含任何第三方游戏资产或商标。
