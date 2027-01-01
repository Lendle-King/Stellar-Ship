# Kestrel 07 · UE 5.6 桌面漫游

用 [V2 样板间](../v2/README.md) 导出的静态网格与烘焙贴图构建一个离线单人关卡。运行时用 C++ 处理漫游、两处座位、近窗观景和个人工作终端。项目固定使用 UE 5.6.x 的 Windows 64 位工具链。

**交付状态**　仓库包含 UE C++ 工程及完整导入数据。首次在 Windows 运行脚本时，UE 会生成原生材质、静态网格和 Habitat.umap。本次显示优化仍需在 Windows 上编译和验收。下图是独立读回 FBX 和贴图后在 Blender 中渲染的检查图，屏幕为编辑器占位画面。UE 运行时的亮度、抗锯齿、文字与帧率需要本机验收。

![FBX 读回全景](Proof/ReadbackHero.jpg)

| [工作台](Proof/ReadbackOffice.jpg) | [卧铺](Proof/ReadbackBed.jpg) | [后舱门](Proof/ReadbackRear.jpg) |
| --- | --- | --- |
| ![桌面](Proof/ReadbackOffice.jpg) | ![床铺](Proof/ReadbackBed.jpg) | ![设备区](Proof/ReadbackRear.jpg) |

## 已部署版本更新与画面设置

关闭本项目的游戏和编辑器，在已有仓库根目录运行。保留原有存档和地图，本次修改无需重新烘焙或传入 `-Reimport`。第一次切换到前向渲染时需等待 UE 编译着色器。

```powershell
git switch ue5-dev
git pull --ff-only origin ue5-dev
Set-Location UE5
.\Deploy.ps1 Test
.\Deploy.ps1 Play -Profile Balanced -MaxFPS 30 -Stats
```

默认 Play 按桌面全屏启动，启用 Windows 高 DPI 支持。按 **V** 循环切换画质，按 **P** 开关状态栏。状态栏左侧为实际画布尺寸，3D 为场景分辨率百分比设置，FPS 为最近约半秒的帧率，CAP 为引擎帧率上限。设置只在本次运行生效。编辑器内嵌预览不切换全局帧率和 3D 比例，请用 Play 或独立程序比较。

| 档位 | 漫游时的 3D 比例（1080p / 1440p / 4K） | 移动 / 静止上限 | 建议用途 |
| --- | --- | --- | --- |
| Balanced 默认 | 100% / 100% / 67% | 45 / 18 FPS | 日常漫游和工作 |
| Eco | 85% / 75% / 50% | 30 / 12 FPS | 降低 GPU 负载，远处细节会变软 |
| Native | 100% / 100% / 100% | 60 / 24 FPS | 看小铭牌、观景或截图，可搭配 30 FPS 上限 |

- 停止移动、转头和变焦约 1.5 秒后降帧。操作终端上限 15 FPS，切到后台上限 8 FPS。额外的 `-MaxFPS` 可指定 15 到 60 之间的整数，只会调低各档上限。实际帧率还受硬件、窗口状态和系统限制。
- 所有档位的操作提示和按 E 打开的工作界面都以输出尺寸绘字。Balanced 与 Eco 在终端打开时将背后的三维场景降至 50%，退出后恢复。场景中实际显示器仍使用 1280 × 612 纹理，斜视和远看受像素覆盖限制。近看门框铭牌可以按住右键放大。
- 在 4K 或超宽屏上，即使使用相同帧率，全屏也可能比旧的 1600 × 900 窗口更耗 GPU。若注重小字且用 1080p 或 1440p，先尝试上面的命令。4K 上优先省电可选 `-Profile Eco`，优先看清窗外与舱内细节可选 `-Profile Native -MaxFPS 30`。
- `-Stats` 额外请求开发版的 `stat unit`。关闭其他实时预览，在同一窗口尺寸、相同机位、同一帧率上限下切换 V，对比 GPU 毫秒数和 Windows 任务管理器中该进程的 GPU 3D 占用。待着色器编译结束后，分别观察转头、停留 5 秒和进入终端。锁帧可以减少每秒绘制次数，单帧 GPU 耗时未必同步下降。使用 `-Windowed` 可按旧的 1600 × 900 窗口尺寸复查。
- 如果平时运行打包版，请重新执行 `.\Deploy.ps1 Package`，并启动新输出目录下的程序。可从包含 exe 的目录执行 `.\StellarShip.exe -KestrelProfile=Native -KestrelMaxFPS=30 -KestrelStats`。打包版的 P 状态栏无需开发控制台。

## 首次运行

1. 用 Epic Games Launcher 安装 **Unreal Engine 5.6.x**，勾选 Windows 目标平台。安装 **Visual Studio 2022 17.14**，选「使用 C++ 的游戏开发」、MSVC v143 x64/x86 工具和 Windows 10/11 SDK 10.0.22621 或更新版本。只运行已打包的版本时无需开发工具。
2. 用 Git 拉取项目到短路径，建议使用本地磁盘。先关闭这个项目的 Unreal Editor。资源已预烘焙，部署无需 Blender、额外 Python、Node.js 或数据库服务。
3. 打开 PowerShell 执行下面的命令。首次启动需要编译 C++、导入资产和编译着色器。

```powershell
git clone --branch ue5-dev --single-branch --depth 1 https://github.com/Lendle-King/Stellar-Ship.git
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
| `.\Deploy.ps1 Check` | 检查 22 个输入文件的 SHA-256，无需安装 UE |
| `.\Deploy.ps1 Prepare` | 编译编辑器模块，首次或导入数据变化时生成原生资产 |
| `.\Deploy.ps1 Test` | 先 Prepare，再实际启动 UE 的游戏模式进行自检，自检不读取或写入个人存档 |
| `.\Deploy.ps1 Play` | 先 Prepare，再全屏运行游戏模式，可加 `-Windowed` 使用 1600 × 900 窗口 |
| `.\Deploy.ps1 Editor` | 先 Prepare，再打开生成的关卡编辑 |
| `.\Deploy.ps1 Prepare -Reimport` | 重导入并替换 Generated 下的生成资产和带 KS_Auto 标签的关卡对象。手工编辑请先另存到其他目录 |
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

**建议验收路线**　Test 显示 `KESTREL_RUNTIME_PASS` 后，启动 Play，坐到工作椅上，打开终端，给 Reading 加 5 分钟。退出终端并起身，走到窗边，分别检查坐姿、近窗和变焦。退出程序再启动，确认 Reading 已保留。Test 检查 11 个模型、屏幕渲染目标和模式切换，不评估 GPU 帧率或输入手感。

## Windows 打包

先关闭本项目的编辑器和游戏窗口，在 UE5 目录执行以下命令。

```powershell
.\Deploy.ps1 Package
# 如需指定输出路径，可改用
.\Deploy.ps1 Package -Archive 'D:\Builds\Kestrel'
```

默认输出至 `UE5\Out`。脚本会查找 StellarShip.exe 并打印它所在的目录。分发时复制**完整的 Windows 打包目录**，保留 Engine、StellarShip 和对应资源。建议在另一台没有 UE 编辑器的电脑上启动一次，检查地图、终端存档和关卡退出。目标机若缺少运行库，可检查包内 Engine\Extras\Redist 下的先决条件安装程序。

故障定位可从 `Saved\Logs\StellarShip.log` 开始。编译报错先检查 UE 版本与 MSVC、SDK 组件。缺少地图请先运行 Prepare，必要时用 -Reimport。导入阶段会检查尺寸、方向和三角面。如果出现 FBX 坐标错误，先检查 [DefaultEngine.ini](Config/DefaultEngine.ini) 中的旧版 FBX 导入开关。启动自检失败时，检查 `Saved\Kestrel.smoke` 和日志。资源哈希不符时请先确认是否有自己的改动。

## 技术取舍与复现

- 约 29.6 MiB 的导入数据，11 个 FBX、10 张 PNG、567,733 个导出三角面。数字不包括 UE 运行库和打包开销。物理边界按这个固定房间的平面布局编写，家具位置发生变化后须同步修改 [HabitatCore.h](Source/StellarShip/HabitatCore.h)。
- 在 Blender 中求值、合批和重新展开 UV，用 Cycles 烘焙光照并降噪。UE 采用双面 Unlit 材质显示烘焙图，地球和星空是独立几何体。保留轨道观测窗和原有冷暖分区，省去实时 GI、动态阴影和重型后处理。代价是金属反射和阴影不会随视点动态更新，玻璃弱反光已省略，近看可能出现贴图接缝。
- 针对全烘焙的房间启用前向渲染和 FXAA，去掉跨帧混合，转动时细线可能有锯齿或闪烁。8 倍各向异性过滤用于斜视表面。生成网格的贴图请求保留完整 mip 层级，增加少量纹理驻留开销。原始烘焙贴图和模型分辨率未变，低分辨率源素材的细节仍有限。
- [assemble.py](Tools/assemble.py) 只在编辑器执行。[Habitat.cpp](Source/StellarShip/Habitat.cpp) 用 CanvasRenderTarget2D 更新场景内显示器，交互界面与显示器共享布局，各自按实际尺寸使用 Slate 字形。终端打开时暂停重绘被遮住的实体屏幕，关闭时同步。关卡、材质和模型生成在 `Content/Generated`，已排除版本控制。手动扩展请复制关卡。素材沿用 [V2 的 CC0 资源清单](../v2/README.md#外部素材与许可)。
- 已在 Linux 用 Blender 4.3.2 完成烘焙和 FBX 读回。独立 C++ 测试覆盖交互顺序、15,000 次随机移动、计时和跨日统计。已在 PowerShell 7 测试哈希校验，并使用替代工具测试带空格路径、重复构建与故障中止流程。本次新增的帧率、分辨率和字号策略有独立 C++ 测试，启动参数通过 PowerShell 7 模拟验证。Windows UE 的编译、打包、画面和性能仍需实机验证。

以下命令仅供修改了 V2 源模型后的开发者使用，会覆盖 Payload 内的文件。使用官方 Blender 4.3.2 和随附的 OpenImageDenoise 2。运行后再执行 Prepare -Reimport。

```powershell
$B = 'C:\Program Files\Blender Foundation\Blender 4.3\blender.exe'
& $B -b ..\v2\Kestrel.blend --python-exit-code 1 -P Tools\export.py
& $B -b ..\v2\Kestrel.blend --python-exit-code 1 -P Tools\screen.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_payload.py --
```

独立 C++ 测试可在 VS 开发者命令提示符下运行。

```bat
cl /std:c++20 /EHsc Tests\core_test.cpp /Fe:core_test.exe
core_test.exe
```
