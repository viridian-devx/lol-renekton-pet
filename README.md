# 荒漠屠夫主题桌面宠物（Python + PyQt6）

> **版权与合规声明**：本仓库**仅包含原创 Python 源代码、原创程序化备用造型与本地资源构建脚本**，**不包含、不分发**任何《英雄联盟》/ 雷克顿的 3D 模型、贴图、原画、技能图标、音效或中文配音文件。所有第三方游戏商标、角色形象与资产版权均归 **Riot Games, Inc.** 及其授权方所有；本项目为非商业开源学习工具，未获 Riot Games 或腾讯背书或赞助。

一款基于 **Python + PyQt6** 的 Windows 透明置顶桌面宠物，**克隆即可直接安装运行**！默认自带 100% 原创程序化沙漠鳄鱼战士动画与离线音效（零版权依赖），同时也支持在本地一键导入你自己合法准备的 `.glb` 骨骼动画模型与本机正版客户端语音。

## 🚀 一键直接安装与启动（无需任何游戏文件）

### 方式一：双击一键安装（推荐）

1. 克隆仓库或点击 GitHub 页面 **Code → Download ZIP** 解压：
   ```powershell
   git clone https://github.com/Eric-gui-1/lol-renekton-pet.git
   cd lol-renekton-pet
   ```
2. **双击 `install.bat`** —— 会自动完成：
   - 安装依赖（`PyQt6`、`numpy`、`Pillow`，可选 `edge-tts`）
   - 自动初始化开箱即用的原创动画帧与离线音效（如本机已放入 `assets/official/renekton.glb` 则自动烘焙该模型）
   - 可选创建桌面快捷方式
   - 直接静默启动桌宠！

### 方式二：命令行直接运行

```powershell
pip install -r requirements.txt
python main.py
```

即使跳过 `install.bat`，首次直接运行 `python main.py` 时也会自动生成可运行的原创动画与音效，不会报错闪退。

之后日常启动只需双击 **`start_silent.vbs`**（无黑框静默）或 **`start_renekton.bat`**（带日志窗口）。

## ✨ 功能特性

- **15 套多帧透明动画状态机**：待机（`idle1/idle2`）、奔跑巡逻（`run`）、普攻（`attack1`）、Q/W/红怒W/E/R 技能、嘲讽/跳舞/大笑/讲笑话、躺平睡觉（`Zzz`）与拎起挣扎。
- **拖拽文件用 W「冷酷捕猎」摧毁**：
  - 支持一次拖入单个或多个文件 / 文件夹。
  - **默认安全模式**：调用 Windows 原生 `SHFileOperationW` 将目标移至 **Windows 回收站**（可随时还原），默认开启**确认弹窗**与**系统/根目录保护**。
  - 怒气 `< 50` 触发二连斩（`spell2_w`）并回复 `+15` 怒气；怒气 `>= 50` 消耗 `50` 怒气触发强化三连重斩（`spell2b_w_emp`）+ 红色双重 X 刀光 + 震屏 + 碎纸屑爆裂。
- **R「终极统治」与 60 FPS 特效**：体型放大 1.28 倍、暗金沙暴旋涡与电弧环绕持续回怒；内置水平旋风刀光、治疗十字、眩晕星环、飘字伤害、怒气条与暗金风格台词气泡。
- **右键一键导入/升级资源**：无需手敲命令即可在右键菜单 →「资源与导入」中切换造型或导入本地模型。

## 📦 可选：在本地升级为自定义 `.glb` 动画与本机客户端语音

### 1. 导入 `.glb` 骨骼动画模型
- **菜单操作（最简单）**：右键桌宠 → **「资源与导入」→「导入自定义 .glb 模型并烘焙...」**，选择你的 glTF 2.0 动画模型（需含 `Idle1`/`Run`/`Spell1`–`Spell4` 等轨道），完成后自动热重载。
- **命令行方式**：将模型放入 `assets/official/renekton.glb`，运行：
  ```powershell
  python bake_glb_animations.py
  ```

### 2. 提取本机正版客户端语音与音效（可选，严格只读）
```powershell
pip install zstandard xxhash
# 需自行下载 vgmstream-cli（https://github.com/vgmstream/vgmstream/releases）
python extract_local_audio.py --lol-dir "你的英雄联盟安装路径" --vgmstream "vgmstream-cli.exe 路径"
```
> 程序会按 `.ogg` → `.wav` → `.mp3` 优先级自动读取 `assets/audio/vo_<id>.*`；也可使用开源工具 [`Virace/lol-audio-unpack`](https://github.com/Virace/lol-audio-unpack) 自行提取。若没有客户端，可在右键菜单点击「生成离线音效 / 默认语音」或运行 `python build_audio.py`。

### 3. 可选图标 `assets/icons/`
在本地自行放入 `skill_p.png`、`skill_q.png`、`skill_w.png`、`skill_e.png`、`skill_r.png`、`renekton_circle_0.png`（及可选 `renekton.ico`）即可显示图标；缺失时程序自动回退纯文字菜单与 `idle1` 首帧托盘图标。

## 🎮 操作说明

| 操作 | 效果 |
| --- | --- |
| **拖入文件 / 文件夹** | 触发 W「冷酷捕猎」摧毁目标（默认弹确认框并移至回收站） |
| **左键单击** | 互动普攻 +6 怒气（睡觉时唤醒） |
| **左键按住拖拽** | 拎起并随移动摇摆，可放到屏幕任意位置 |
| **左键双击** | 随机释放 Q / W / E / R 技能 |
| **右键点击** | 打开暗金菜单（技能、表情、文件删除模式、拉满红怒、资源与导入、大小、音量、置顶、自动巡逻、退出） |
| **系统托盘** | 召唤回右下角、选择文件摧毁、触发 R 技能、退出 |

### 文件摧毁安全机制

- **安全模式（默认）**：仅调用 Windows `SHFileOperationW` 移至回收站，可随时还原。
- **永久粉碎模式**：需在右键菜单显式切换，且每次执行均强制弹出二次确认框。
- **根目录保护**：内置拒绝删除盘符根目录、`Windows`、`Program Files` 及用户主目录。

## 📁 仓库结构

```text
lol-renekton-pet/
├── install.bat                  # 一键安装依赖、初始化资源、创建快捷方式并启动
├── setup_assets.py              # 自动资源初始化与本地客户端检测脚本
├── generate_placeholder_pet.py  # 100% 原创程序化沙漠鳄鱼战士 15 套动画生成器
├── main.py                      # 启动入口（单实例保护 + 缺资源自动初始化）
├── pet_window.py                # 透明主窗口、状态机、动画播放、拖放、右键菜单与导入面板
├── vfx.py                       # 60 FPS QPainter 特效系统
├── file_destroyer.py            # Windows 回收站安全删除与危险路径保护
├── quotes.py                    # 台词文本与动作分类映射表（可自由替换）
├── bake_glb_animations.py       # 本地 glTF 2.0 (.glb) 动画烘焙脚本
├── extract_local_audio.py       # 本地客户端只读音频提取脚本（可选）
├── build_audio.py               # 程序化音效与可选 TTS 语音生成脚本
├── render_official_renekton.py  # 备用 SKN 摆姿渲染脚本（可选）
├── build_sprites.py             # 备用白底抠图脚本（可选）
├── start_silent.vbs             # 无控制台静默启动
├── start_renekton.bat           # 带控制台启动
├── requirements.txt             # Python 依赖清单
├── .gitignore                   # 忽略全部本地资源 assets/ 与缓存
└── LICENSE                      # MIT 协议（仅限本仓库原创源代码）
```

## ❓ 常见问题

1. **双击 `install.bat` 提示未检测到 Python？**
   - 请安装 Python 3.10+（推荐 3.11），安装时勾选 **Add Python to PATH**。
2. **双击 `start_silent.vbs` 没反应？**
   - 双击 `start_renekton.bat` 查看具体报错；确认已运行 `pip install -r requirements.txt` 且 `pythonw.exe` 在 `PATH` 中。
3. **想先体验原创造型再导入自己的模型？**
   - 直接运行 `install.bat` 即可体验；之后随时可在右键菜单「资源与导入」热切换或切回原创造型。
4. **想自己做原创角色？**
   - 直接替换 `assets/anims/` 中符合 `manifest.json` 格式的 PNG 精灵条并修改 `quotes.py` 即可！

## 📄 开源协议

本仓库原创源代码遵循 [MIT License](LICENSE)。该协议**仅适用于源代码本身**，不包含任何第三方游戏资产或商标。
