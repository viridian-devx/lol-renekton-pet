# 荒漠屠夫 · 雷克顿桌面宠物（LoL Renekton Desktop Pet）

基于 **Python + PyQt6** 制作的 Windows 透明置顶桌面宠物，完整包含《英雄联盟》**荒漠屠夫 · 雷克顿（经典原皮）**的 **15 套召唤师峡谷实机 3D 动作动画**、**38 条国服原版中配语音**、**7 个实机技能音效**与官方技能图标，支持 **把文件拖给他用 W「冷酷捕猎」斩碎删除**（默认安全移至 Windows 回收站）。

**下载即用，无需自己准备游戏客户端或手动导出模型！**

![实机动画帧预览](assets/anims/_ingame_preview.png)

## 🚀 一键安装与启动

### 方式一：双击一键安装（推荐）

1. 克隆仓库或点击 GitHub 页面 **Code → Download ZIP** 下载并解压：
   ```powershell
   git clone https://github.com/viridian-devx/lol-renekton-pet.git
   cd lol-renekton-pet
   ```
2. **双击 `install.bat`** —— 自动安装依赖（`PyQt6`、`numpy`、`Pillow`）、创建带官方头像的桌面快捷方式并直接静默启动雷克顿！

### 方式二：命令行启动

```powershell
pip install -r requirements.txt
python main.py
```

之后日常启动只需双击桌面快捷方式、**`start_silent.vbs`**（无黑框静默）或 **`start_renekton.bat`**（带日志窗口）。

## ✨ 核心功能

- **15 套官方实机骨骼动画**（内置于 `assets/anims/`，共 200+ 帧）：
  - `Idle1 / Idle2`：原版低伏前倾待机呼吸
  - `Run`：自动巡逻奔跑
  - `Spell1`（Q - 巨鳄狂袭）：原版跃起旋风挥斩 + 水平环状刀光 + 治疗十字
  - `Spell2`（W - 冷酷捕猎）/ **`Spell2b`（红怒强化 W）**：原版连斩 + 眩晕星环 + 碎纸屑爆裂
  - `Spell3`（E - 横冲直撞）：原版贴地前扑冲刺 + 残影与沙尘粒子
  - `Spell4`（R - 终极统治）：原版仰天举刀咆哮、体型放大 1.28 倍、暗金沙暴旋涡与电弧环绕 10 秒并持续回怒
  - `Attack1`（普攻）、`Taunt`（俯身嘲讽 `Ctrl+2`）、`Dance`（跳舞 `Ctrl+3`）、`Laugh`（大笑 `Ctrl+4`）、`Joke`（讲笑话 `Ctrl+1`）、`Death`（躺平睡觉 + `Zzz`）、`Crit`（左键拎起挣扎）
- **38 条国服原版中配语音 + 7 个实机技能音效**（内置于 `assets/audio/`，完全离线播放）：
  - 涵盖登场（*“所有人都得死！”*）、W 摧毁 / 攻击、待机 / 巡逻、R 终极统治（*“你们将知道什么是痛苦！”* 等）、五杀（*“鲜血的海洋！”*）、嘲讽、笑话、原版大笑与内瑟斯彩蛋。
  - 实机音效含 Q、W、红怒 W、W 命中、E、R 与红怒就绪。
- **拖拽文件用 W「冷酷捕猎」摧毁**：
  - 支持一次拖入单个或多个文件 / 文件夹。
  - **默认安全模式**：调用 Windows 原生 `SHFileOperationW` 将目标移至 **Windows 回收站**（可随时还原），默认开启**确认弹窗**与**盘符根目录 / 系统目录保护**。
  - 怒气 `< 50` 时触发原版 `Spell2` 二连斩并获得 `+15` 怒气；怒气 `>= 50` 时消耗 `50` 怒气触发 **`Spell2b` 强化三连重斩 + 红色双重 X 刀光 + 震屏 + 大爆碎纸屑**。
- **官方技能图标暗金菜单 & 系统托盘**：内置 Q/W/E/R/P 图标、圆形头像与 `renekton.ico`。

## 🎮 操作说明

| 操作 | 效果 |
| --- | --- |
| **拖入文件 / 文件夹** | 触发 W「冷酷捕猎」摧毁目标（默认弹确认框并移至回收站） |
| **左键单击** | 互动普攻 +6 怒气（睡觉时唤醒） |
| **左键按住拖拽** | 拎起雷克顿并随移动摇摆，放到屏幕任意位置 |
| **左键双击** | 随机释放 Q / W / E / R 技能 |
| **右键点击** | 打开完整功能菜单（技能、表情、文件删除模式、拉满红怒、大小、音量、置顶、自动巡逻、资源向导、退出） |
| **系统托盘** | 召唤回右下角、选择文件摧毁、触发 R 技能、退出 |

### 文件摧毁安全机制

- **安全模式（默认）**：仅移至 Windows 回收站，随时可还原。
- **永久粉碎模式**：需在右键菜单显式切换，且每次执行均强制弹出确认框。
- **根目录保护**：内置拒绝删除盘符根目录、`Windows`、`Program Files` 及用户主目录。

## 📁 目录结构

```text
lol-renekton-pet/
├── install.bat                  # 一键安装依赖、创建桌面快捷方式并启动
├── main.py                      # 启动入口（单实例保护）
├── pet_window.py                # 透明置顶主窗口、状态机、动画播放、拖放与右键菜单
├── vfx.py                       # 60 FPS QPainter 特效系统
├── file_destroyer.py            # Windows 回收站安全删除与危险路径保护
├── quotes.py                    # 38 条国服原版台词与动作分类映射表
├── setup_wizard.py              # 可视化资源管理/重导入向导
├── setup_assets.py              # 客户端检测、图标拉取、快捷方式与烘焙封装
├── bake_glb_animations.py       # 从 assets/official/renekton.glb 重新烘焙动画条
├── extract_local_audio.py       # 从本机 LOL 客户端只读提取语音/音效
├── start_silent.vbs             # 无控制台静默启动
├── start_renekton.bat           # 带控制台启动
├── requirements.txt             # Python 依赖清单
└── assets/
    ├── anims/                   # 15 套官方实机动画精灵条与 manifest.json
    ├── audio/                   # 38 条国服原版中配 + 7 个实机技能音效 + 2 个交互音效
    ├── icons/                   # 官方 Q/W/E/R/P 技能图标、圆形头像与 renekton.ico
    └── official/                # 参考模型（renekton.glb / .skn / .obj）、贴图、原画与选/禁语音
```

## ❓ 常见问题

1. **双击 `install.bat` 提示未检测到 Python？**
   - 请安装 Python 3.10+（推荐 3.11），安装时勾选 **Add Python to PATH**。
2. **双击 `start_silent.vbs` 没反应？**
   - 双击 `start_renekton.bat` 查看具体报错；确认已运行 `pip install -r requirements.txt` 且 `pythonw.exe` 在 `PATH` 中。
3. **没有声音或音效？**
   - 检查右键菜单「语音与音效」是否开启、音量滑块是否大于 0，以及 Windows 音量合成器是否静音。
4. **想调整桌宠大小或重新调整动画角度？**
   - 右键菜单 →「桌宠大小」可切换 `小 (135px)` / `中 (175px)` / `大 (220px)`；修改 `bake_glb_animations.py` 中的 `YAW_LEFT`、`PITCH` 后重新运行即可重烘。

## ⚠️ 版权与非商业声明

> This project was created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.

本仓库原创源代码遵循 [MIT License](LICENSE)（仅适用于源代码本身）。项目中涉及的《英雄联盟》/ 雷克顿 3D 模型、贴图、原画、技能图标、音效及国服中文配音版权均归 **Riot Games, Inc.** 及其授权方所有，仅作非商业个人学习与同人展示使用；如权利方认为存在不当之处，请提 Issue 或联系维护者立即移除。
