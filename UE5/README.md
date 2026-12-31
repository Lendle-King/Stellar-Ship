# Kestrel 07 · UE 5.6 桌面漫游

用 [V2 样板间](../v2/README.md) 导出的静态网格与烘焙贴图构建一个离线单人关卡。运行时用 C++ 处理漫游、两处座位、近窗观景和个人工作终端。项目固定使用 UE 5.6.x 的 Windows 64 位工具链。

**交付状态**　仓库包含 UE C++ 工程及完整导入数据。首次在 Windows 运行脚本时，UE 会生成原生材质、静态网格和 Habitat.umap。尚未在 Windows 上实际编译 UE 工程或生成 Shipping 程序。下图是独立读回 FBX 和贴图后在 Blender 中渲染的检查图，屏幕为编辑器占位画面。UE 运行时的亮度、抗锯齿、文字与帧率需要本机验收。

![FBX 读回全景](Proof/ReadbackHero.jpg)

| [工作台](Proof/ReadbackOffice.jpg) | [卧铺](Proof/ReadbackBed.jpg) | [后舱门](Proof/ReadbackRear.jpg) |
| --- | --- | --- |
| ![桌面](Proof/ReadbackOffice.jpg) | ![床铺](Proof/ReadbackBed.jpg) | ![设备区](Proof/ReadbackRear.jpg) |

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
| `.\Deploy.ps1 Play` | 先 Prepare，再以 1600 × 900 窗口运行游戏模式 |
| `.\Deploy.ps1 Editor` | 先 Prepare，再打开生成的关卡编辑 |
| `.\Deploy.ps1 Prepare -Reimport` | 重导入并替换 Generated 下的生成资产和带 KS_Auto 标签的关卡对象。手工编辑请先另存到其他目录 |
| `.\Deploy.ps1 Package` | 先 Test，通过后调用 RunUAT 构建 Win64 Shipping 包 |

## 操作与验收

出生点朝向地球。从入口沿中线前进，到右边椅子旁就能看到工作终端提示。继续穿过门框可到达观景长椅。

| 操作 | 按键 |
| --- | --- |
| 移动、观察、加速 | WASD、鼠标、左 Shift |
| 拉近画面、显示或隐藏提示 | 按住鼠标右键、Tab |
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
- 在 Blender 中求值、合批和重新展开 UV，用 Cycles 烘焙光照并降噪。UE 采用双面 Unlit 材质显示烘焙图，地球和星空是独立几何体。保留轨道观测窗和原有冷暖分区，省去实时 GI、动态阴影和重型后处理。代价是金属反射和阴影不会随视点动态更新，玻璃弱反光已省略，近看可能出现贴图接缝。60 FPS 是上限配置，实际性能未测。
- [assemble.py](Tools/assemble.py) 只在编辑器执行。[Habitat.cpp](Source/StellarShip/Habitat.cpp) 用 CanvasRenderTarget2D 更新场景内显示器，交互界面与显示器共享同一套绘制逻辑。关卡、材质和模型生成在 `Content/Generated`，已排除版本控制。手动扩展请复制关卡。素材沿用 [V2 的 CC0 资源清单](../v2/README.md#外部素材与许可)。
- 已在 Linux 用 Blender 4.3.2 完成烘焙和 FBX 读回。独立 C++ 测试覆盖交互顺序、15,000 次随机移动、计时和跨日统计。已在 PowerShell 7 测试哈希校验，并使用替代工具测试带空格路径、重复构建与故障中止流程。Windows UE 的 Test 和 Package 尚待实机执行。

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
