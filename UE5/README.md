# Kestrel 07 · UE 5.6 优化版

从 [ue5-dev 的 4be7c7f](https://github.com/Lendle-King/Stellar-Ship/commit/4be7c7f7fe4c3b787d7838b1d78b57fa19b77710) 分出。目标是原生分辨率漫游，同时减少重复绘制。本分支已完成 Blender 几何读回、独立 C++ 逻辑、输入校验和 PowerShell 模拟流程测试。Windows 上的 UE 编译、GPU 拷贝、LOD、打包、帧时间与画质仍待实机验收。以下为 Blender 读回 LOD0 的渲染图，使用静态占位屏，未模拟 UE 的抗锯齿、背面剔除、压缩和 Slate 界面。

![优化网格读回](Proof/OptimizedHero.jpg)

[工作台](Proof/OptimizedOffice.jpg) · [卧铺](Proof/OptimizedBed.jpg) · [舱门](Proof/OptimizedRear.jpg)

## 已部署版本升级

关闭游戏和编辑器，在仓库根目录运行。已有同名本地分支时改用 `git switch ue5-optimized` 并核对本地改动。新地图在 `Content/Optimized`，不会覆盖旧的 `Content/Generated`。手动修改过旧地图的内容不会自动迁移。两版共用存档槽。

```powershell
git remote set-branches --add origin ue5-optimized
git fetch origin
git switch --track origin/ue5-optimized
Set-Location UE5
.\Deploy.ps1 Check
.\Deploy.ps1 Test
.\Deploy.ps1 Play -Stats
```

默认 Native 在前台所有模式使用 100% 场景比例、60 FPS 上限。首先按 P 查看分辨率、比例和绘制路径。停止转头约 0.35 秒后应从 LIVE 切换到 CACHE，首次启动另有 3 秒预热。移动、变焦、切换姿态或调整窗口后应立即更新。近窗按 E 正对地球时可短暂看到 VISTA，静止后会进入 CACHE。若环境不支持缓存，系统尝试回到 LIVE，查看 `Saved/Logs/StellarShip.log` 里的 Kestrel 提示。P 显示的百分比为引擎场景比例设置，FPS 为短时测量值。

| 模式 | 1080p / 1440p / 4K 的场景比例 | 前台移动 / 静止 / 终端上限 |
| --- | --- | --- |
| Native 默认 | 100% / 100% / 100% | 60 / 60 / 60 |
| Balanced | 100% / 100% / 67% | 45 / 18 / 15 |
| Eco | 85% / 75% / 50% | 30 / 12 / 15 |

V 切档。后两档保留原有节能策略，终端背后的三维画面会降至 50%。所有档位后台上限为 8 FPS。`-MaxFPS 30` 可进一步降帧，基准测试不要使用。`-Windowed` 恢复 1600 × 900 窗口。Play 使用 UE 的独立游戏模式，编辑器内嵌 PIE 不启用缓存和专用观景裁剪。

### 故障隔离

```powershell
.\Deploy.ps1 Play -NoCache -Stats
.\Deploy.ps1 Play -NoVista -Stats
.\Deploy.ps1 Play -NoCache -NoVista -Stats
```

遇到黑屏、窗口残影、界面重影时先关闭缓存，遇到观景穿帮时关闭观景裁剪。打包后可传 `-KestrelNoCache`、`-KestrelNoVista`、`-KestrelStats`。测试针对单玩家 Windows DX11 SDR 窗口和桌面全屏。HDR、VR、分屏、多视口或动态场景扩展请先关闭这两个优化。

## 固定路线 GPU 对比

在 UE5 目录用 PowerShell 执行。先运行一次 Test。对比脚本需要 Git 仓库，浅克隆若缺少固定基线会尝试获取该提交。建议使用短路径如 `D:\Ship`。脚本把旧工程解压到 `Saved/Compare/Base`，只在该临时副本内插入相机路线、统计、统一帧率上限和存档隔离。两版均使用编辑器 Development 的 -game 模式。测试不修改当前分支和个人记录。

```powershell
.\Compare.ps1 -Width 1920 -Height 1080 -IncludeLive
.\Compare.ps1 -Width 1920 -Height 1080 -IncludeLive -Reverse
```

指定符合显示器的尺寸。测试使用固定窗口、100% 场景比例、60 FPS 上限、关闭垂直同步。保持窗口前台，勿操作或改变尺寸。检查输出的 Size 与目标一致。首轮用来预热着色器和磁盘缓存，之后交替顺序重复至少三轮，保持电源模式和显卡设置一致。

| 运行 | 内容 |
| --- | --- |
| Base | 固定旧版，保留旧几何、材质和 Canvas |
| Optimized | 本分支，启用图像缓存与观景裁剪 |
| Live | 本分支，关闭缓存与观景裁剪，用于观察资产、LOD 和界面改造的净效果 |

路线预热 300 帧，随后依次走廊移动 Walk、入口静止 Entry、工作椅 Chair、静态工作界面 Terminal、窗前小幅转动 Pan、观景静止 Vista。每段 360 帧，舍弃开头 90 帧。场景变化按帧索引驱动。倒计时和存档交互请另做手工验收。

结果写入 `Saved/Compare/时间戳/`。打开 `Summary.csv`，检查以下指标。

- 先看 Walk、Pan 的 GPUP50ms、GPUP95ms 和 FrameP95ms。GPU 时间越短越好，60 FPS 的总帧预算约 16.67 ms。锁帧会使总帧时间接近上限。比较同一场景的 GPU 毫秒，降幅为 `(Base - Optimized) / Base`。
- 对比 Entry、Chair、Terminal 的 CachePct，稳定时应接近 100%，Walk 应接近 0%。Pan 与 Vista 的 VistaPct 应接近 100%。若缓存未命中，请保留日志并检查显示模式、是否失焦和渲染目标格式。
- 部分驱动或引擎版本没有有效的 GPU 总耗时列。脚本会显示 N/A，不能将其视为 0 ms。用 Unreal Insights 打开同目录的 .utrace 文件，检查 GPU 轨道中的 BasePass、PostProcessing、Slate 和拷贝事件。需要定位特定帧时另开 Play，在开发控制台用 `stat unit`、`stat gpu`、`stat RHI` 和 `ProfileGPU`。GPU 查询若在跳过场景的帧停更，应以 GPU 轨道、显卡功耗与系统工具交叉确认。
- 原版日常静止有降帧，本次基准统一帧率以隔离每帧渲染成本。真实长时间功耗请额外用相同显示设置比较两版默认配置。若移动时 GPU 时间或 P95 回退，应检查新增纹理采样和分区带来的绘制批次。
- 对比同机位原生截图，重点看舱门铭牌、寝具边缘、扶手、星空和屏幕。检查转头、连续缩放、切屏、窗口缩放、开关终端、跨分钟计时、退出再进入。基准测试不验证画面内容。

## 首次运行

1. 用 Epic Games Launcher 安装 **Unreal Engine 5.6.x**，勾选 Windows 目标平台。安装 **Visual Studio 2022 17.14**，选「使用 C++ 的游戏开发」、MSVC v143 x64/x86 工具和 Windows 10/11 SDK 10.0.22621 或更新版本。只运行已打包的版本时无需开发工具。
2. 用 Git 拉取项目到短路径，建议使用本地磁盘。先关闭这个项目的 Unreal Editor。资源已预烘焙，部署无需 Blender、额外 Python、Node.js 或数据库服务。
3. 打开 PowerShell 执行下面的命令。首次启动需要编译 C++、导入资产和编译着色器。

```powershell
git clone --branch ue5-optimized --single-branch --depth 1 https://github.com/Lendle-King/Stellar-Ship.git
Set-Location Stellar-Ship\UE5
.\Deploy.ps1 Check
.\Deploy.ps1 Test
.\Deploy.ps1 Play
```

默认引擎路径为 `C:\Program Files\Epic Games\UE_5.6`。自定义安装时，在同一窗口执行下面的命令再运行 Test 和 Play。示例路径应替换为自己的路径，指定包含 Engine 子目录的安装根目录。

```powershell
$env:UE_ROOT = 'D:\Epic\UE_5.6'
```

若系统限制本地脚本，先阅读 [Deploy.ps1](Deploy.ps1)，在组织策略允许的情况下，可对当前 PowerShell 进程设置 `Set-ExecutionPolicy -Scope Process RemoteSigned`。也可以从已配置的 PowerShell 终端启动。

| 命令 | 作用 |
| --- | --- |
| `.\Deploy.ps1 Check` | 检查 53 个输入文件的 SHA-256，无需安装 UE |
| `.\Deploy.ps1 Prepare` | 编译编辑器模块，首次或导入数据变化时生成原生资产 |
| `.\Deploy.ps1 Test` | 先 Prepare，再实际启动 UE 的游戏模式进行自检，自检不读取或写入个人存档 |
| `.\Deploy.ps1 Play` | 先 Prepare，再全屏运行游戏模式，可加 `-Windowed` 使用 1600 × 900 窗口 |
| `.\Deploy.ps1 Editor` | 先 Prepare，再打开生成的关卡编辑 |
| `.\Deploy.ps1 Prepare -Reimport` | 重导入并替换 Optimized 下的生成资产和带 KS_Auto 标签的关卡对象。手工编辑请先另存到其他目录 |
| `.\Deploy.ps1 Package` | 先 Test，通过后调用 RunUAT 构建 Win64 Shipping 包 |

## 操作与验收

出生点朝向地球。从入口沿中线前进，到右边椅子旁就能看到工作终端提示。继续穿过门框可到达观景长椅。

| 操作 | 按键 |
| --- | --- |
| 移动、观察、加速 | WASD、鼠标、左 Shift |
| 拉近画面、显示或隐藏提示 | 按住鼠标右键、Tab |
| 切换画质、开关性能栏（独立游戏） | V、P |
| 在工作椅或观景长椅坐下，再按起身 | F |
| 靠近工作台打开终端，或在观景区进入近窗视角 | E |
| 退出当前界面或坐姿 | Q 或 Esc，编辑器预览时请用 Q |
| 终端内选择条目、增减 5 分钟 | 上下键、左右键 |
| 开始或停止 25 分钟专注计时 | 终端内按空格 |
| 步行时退出游戏 | Q，再按 Enter 确认，再按 Q 可取消 |

在座位上打开终端或观景时，第一次退出回到座位，再按 F 回到原来的站立位置。终端界面用英文，以便在未附加中文字体的 Windows 包中显示。可记录专注、运动、阅读、维护和日志。游戏使用本机日期，从零开始。修改完成即保存，14 天图表只统计专注时间。计时器离开终端后继续，按整分钟记入专注。退出程序后保留已记入的分钟，未完成的倒计时不会恢复。

数据采用本机 UE SaveGame，槽名 `Kestrel_Personal_01`。开发运行时可在项目 `Saved/SaveGames` 查找，Shipping 版通常位于 `%LOCALAPPDATA%\StellarShip\Saved\SaveGames`。两种运行方式可能使用不同存档目录。Blender 的 log.example.json 仅用于编辑器占位图，游戏不自动读取其中的示例数字。

**建议验收路线**　Test 显示 `KESTREL_RUNTIME_PASS` 后，启动 Play，坐到工作椅上，打开终端，给 Reading 加 5 分钟。退出终端并起身，走到窗边，分别检查坐姿、近窗和变焦。退出程序再启动，确认 Reading 已保留。Test 检查 32 个模型、视口类和分区标签、屏幕渲染目标和模式切换，不评估 GPU 帧率或输入手感。

## Windows 打包

先关闭本项目的编辑器和游戏窗口，在 UE5 目录执行以下命令。

```powershell
.\Deploy.ps1 Package
# 如需指定输出路径，可改用
.\Deploy.ps1 Package -Archive 'D:\Builds\Kestrel'
```

默认输出至 `UE5\Out`。脚本会查找 StellarShip.exe 并打印它所在的目录。分发时复制**完整的 Windows 打包目录**，保留 Engine、StellarShip 和对应资源。建议在另一台没有 UE 编辑器的电脑上启动一次，检查地图、终端存档和关卡退出。目标机若缺少运行库，可检查包内 Engine\Extras\Redist 下的先决条件安装程序。

故障定位可从 `Saved\Logs\StellarShip.log` 开始。编译报错先检查 UE 版本与 MSVC、SDK 组件。缺少地图请先运行 Prepare，必要时用 -Reimport。导入阶段会检查尺寸、方向和三角面。如果出现 FBX 坐标错误，先检查 [DefaultEngine.ini](Config/DefaultEngine.ini) 中的旧版 FBX 导入开关。启动自检失败时，检查 `Saved\Kestrel.smoke` 和日志。资源哈希不符时请先确认是否有自己的改动。

## 资产和渲染实现

- 源资源沿用 [V2 许可及清单](../v2/README.md#外部素材与许可)。原始 22 个输入保留在 Payload。Optimized 存放 29 个新网格、共享表面纹理和布局，复用原始地球、星空和显示器。原生资产由编辑器生成，Windows 部署无需 Blender。
- [optimize.py](Tools/optimize.py) 只对正体积、闭合且方向一致的连通体做背面检查，移除对所有允许眼位均背向的三角形。布料和坐垫保留双面。运行时 LOD0 从 567,733 减至 526,660 三角面。32 个区域中 12 个单面，17 个较大网格让 UE 在导入时生成 65% 和 35% 目标比例的远景 LOD，实际结果见导入日志。为避免轮廓和烘焙 UV 损伤，近景保留高精度。
- UV0 延用原本含颜色的烘焙光照，UV1 为十个硬表面分区叠加共享的 512 像素、48 cm 周期细纹。八组铭牌使用独立的原始矢量轮廓与常量颜色。未重新分解所有材质的漫反射和光照，源烘焙已经损失的图案无法靠细纹恢复。
- 固定观景眼位的保守可见性按三角形预计算，覆盖 72° 水平视野、宽高比至少 4:3 及有限转动余量。进入安全范围只保留 Orbit 和 Stars 共 34,678 三角面。越界恢复全部组件。普通漫游按分区边界和引擎剔除处理。改变相机轴约束、走动范围、眼高或模型位置时必须重建并复核。
- [KestrelViewport.cpp](Source/StellarShip/KestrelViewport.cpp) 在 Slate 合成前通过 RHI 保存一次场景颜色，使用渲染线程确认的序号复用，命中时跳过世界绘制。状态变化、方向、FOV、视口尺寸、贴图刷新和失焦使缓存失效。当前只面向静态飞船，新增动画、动态光源或其他渲染变化须同步更新 SceneRevision 或禁用缓存。GPU 仍需传输和合成画面，缓存另占一张同尺寸颜色纹理。
- [Habitat.cpp](Source/StellarShip/Habitat.cpp) 的交互层使用 Slate，场景内的显示器保留 CanvasRenderTarget，编辑期间暂停重绘，退出同步。专注倒计时不依赖界面绘制频率。

### 开发者复现

仅需检查已提交的资源时运行最后一行。重新生成会改写优化网格与清单，先备份手工修改。改变 V2 设计时先按原 [导出脚本](Tools/export.py)、[显示器脚本](Tools/screen.py)、[原始输入检查](Tools/check_payload.py) 重建 Payload，并同步调整铭牌筛选位置、相机可达范围、分区计数和校验条件。

```powershell
$B = 'C:\Program Files\Blender Foundation\Blender 4.3\blender.exe'
& $B -b --factory-startup --python-exit-code 1 -P Tools\optimize.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py
```

独立逻辑测试可在 Visual Studio 开发者命令提示符运行。

```bat
cl /std:c++20 /EHsc Tests\core_test.cpp /Fe:core_test.exe
core_test.exe
```
