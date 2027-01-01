# 全舱表面与预计算反射

本文记录 95e1795 的基础材质。当前版本在这层之上加入了[舱内配色和视角相关金属](Optics.md)。下文关于静态探针和采样数的描述适用于基础版本。

## 设计取舍

Windows 部署使用仓库里的成品，无需安装 Blender、Python 或下载原素材。UE 编辑器从 [catalog.json](Optimized/Surfaces/catalog.json) 读取分区与贴图关系。每个分区在 UV0 上采样一张包含静态光照的独立 RGB 图集，已有 UV1 的硬表面保留原来的一次平铺细节采样。UE 不导入制作时使用的法线、粗糙度、金属度图和环境探针。长椅软装、屏幕、星空、地球和矢量铭牌保留专用路径。

| 分区 | 图集 | 细节采样 | 重点处理 |
| --- | --- | --- | --- |
| Shell | 2048² | Satin | 舱壁、顶板、地板、边缘压线 |
| Portal | 2048² | Brush | 门框、扶手、观察窗金属 |
| Airlock | 2048² | Brush | 舱门、锁件、供给柜和导管 |
| Berth | 2048² | Loom | 柜门、卧铺软包、枕套、床垫 |
| Console | 2048² | Desk | 工作台、椅背、台面和金属沿 |
| Details | 2048² | 无 | 仪器、显示器框架与小道具 |
| Fabric | 2048² | 无 | 编织被面、折痕、缝线与帘布 |
| Lounge | 1024² | 无 | 观景区柜体、把手、光学设备 |

表中细节采样只适用于原本已有 grain 标记的网格。四张 512² 细节图替换共用的 Finish 采样，每个材质实例仅绑定其中一张，UV1 周期为 48 cm。旧图保留用于复现更新前的渲染。

### 烘焙与局限

1. [源材质提取](Tools/material_source.py) 在合并前读取 V2 对象材质、边界与世界坐标，再与 Payload 角点匹配。沿用旧光照的对象包括发光件、纸面、植物等，以及未能可靠匹配的三角形。本次只有 Fabric 的 201 个小三角形未能匹配，面积合计约 0.0006 平方米。
2. [图集分配](Tools/charts.py) 为四个重点分区的金属件和其余表面分配独立区域。6,023 个 UV 岛均预留四像素边界。优先分配近景扶手、柜门和枕套，减少背板等低优先级表面的份额。例如门框扶手的平均纹理密度约从 103 提至 359 像素/米，供给柜从 109 提至 228 像素/米。这些是按表面积与 UV 面积估算的图集密度，原始间接光精度仍受旧图限制。
3. [几何光栅化](Tools/atlas_geometry.py) 保存三角形与纹理像素的重心坐标。[反射捕获](Tools/check_optimized.py) 在后舱、卧铺、工作台、走廊和观察窗生成五张 1024 × 512 线性全景。探针从旧版烘焙场景采集，避免循环叠加。
4. [离线着色](Tools/surface_bake.py) 按对象选择扫描材质和局部探针。使用表面法线与代表性观察方向计算反射向量，用粗糙度在三档预滤波结果间插值，加上灯带近似高光和边缘响应。金属件保留冷暖反差，织物按物理尺寸采样。极小零件从原光照图回填，UV 岛各自扩边，防止背景黑色进入 mip。这里只近似静态方向反射，移动时不能产生视差或更新反射中的物体。
5. [UE 组装](Tools/assemble.py) 使用已有材质节点与静态网格组件。卧铺织物图集使用 BC7，其他新增图集沿用默认颜色压缩。未开启 Lumen、SSR、实时立方体捕获或新动态光源。反射若需跟随动态物体，须另行设计并实测。

## 实测与估算

- Blender 4.3.2 在 LOD0 读回全部 32 个网格，合计 526,660 个三角形。与 e037beb 比较，顶点位置、面顺序、UV1、组件数量、材质采样分支和观景裁剪标记一致。11 个网格修改 UV0，通过反解对回旧坐标。四张重排图集未出现矩形边界交叠。
- 同一机位各渲染 11 张 1280 × 720 图像。地球近窗和变焦解码图像像素差为零。对比图见 [README](README.md)。验证使用 Blender 发光材质模拟 UE 的静态颜色，未模拟实际 UE 纹理压缩、抗锯齿、LOD 切换和 Slate。
- 按 Windows 默认不透明 RGB 采用 BC1、每张图加载完整 mip 链估算。Airlock 与 Berth 从 1024² 升至 2048² 合计约增加 4 MiB，Fabric 改用 BC7 约增加 2.67 MiB，四张细节图替换一张约增加 0.5 MiB，合计约增加 **7.17 MiB**。不含编辑器保留的旧资源、DDC 和驱动对齐。实际占用取决于平台、压缩与驻留情况。
- 以上没有测量 Windows GPU 帧时间。通过 [Compare.ps1](Compare.ps1) 的 `-BeforeSurfaces` 与本次重构前的 [e037beb](https://github.com/Lendle-King/Stellar-Ship/commit/e037beb0d44a8b593943b72405eed0b83f611ce4) 对比。两版使用同一 Optimized 地图路径、原生分辨率、帧率上限与缓存策略。自动路线不覆盖所有近景，需另行检查缓慢移动时的扶手、柜门细线、斜视墙缝和被面。用 `stat RHI` 和 GPU 轨道检查绘制调用与 BasePass。若 GPU 统计为 N/A，请用 Unreal Insights 的 GPU 轨道。

## 免费素材与署名

项目不依赖在线素材服务。制作时使用的原图下载地址及 SHA-256 见 [cc0_inputs.json](Tools/cc0_inputs.json)。

- [ambientCG](https://docs.ambientcg.com/license/) 的 [Metal 011](https://ambientcg.com/view?id=Metal011)、[Metal 032](https://ambientcg.com/view?id=Metal032)、[Plastic 010](https://ambientcg.com/view?id=Plastic010)、[Fabric 026](https://ambientcg.com/view?id=Fabric026)、[Fabric 048](https://ambientcg.com/view?id=Fabric048)，均为 CC0 1.0。采用金属、涂层细纹、罗纹及软包压纹。
- [Poly Haven](https://polyhaven.com/license) 的 [Cotton Jersey](https://polyhaven.com/a/cotton_jersey)、[Wool Boucle](https://polyhaven.com/a/wool_boucle)，均为 CC0。使用颜色、OpenGL 法线和 ARM 通道，重新配色并合成。其他 V2 模型及 NASA 地球来源见 [原说明](README.md)。

## 开发者复现

只做部署时跳过本节。以下在 UE5 目录运行，需完整仓库和 Blender 4.3.2。工具会改写生成文件，建议使用干净的工作副本。保留已提交的 Surfaces 文件直至新一轮烘焙完成。更改模型拓扑时，先重建 Payload 和几何筛选规则。若需要复现原网格顺序，按 [开发者复现](README.md#开发者复现) 设置 MESHOPT_LIB。

```powershell
$B = 'C:\Program Files\Blender Foundation\Blender 4.3\blender.exe'
py -3.12 -m venv Saved\material-env
$P = '.\Saved\material-env\Scripts\python.exe'
& $P -m pip install numpy scipy pillow
& $P Tools\cc0_inputs.py
& $B -b ..\v2\Kestrel.blend --python-exit-code 1 -P Tools\material_source.py
& $P Tools\charts.py
& $P Tools\atlas_geometry.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\optimize.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --probes
& $P Tools\surface_bake.py
& $P Tools\flight_finish.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --flight-probes
& $P Tools\prefilter.py
& $P Tools\surface_manifest.py
.\Deploy.ps1 Check
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --baseline
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py
```

中间数据在 `Saved/Materials`，对照图在 `Saved/Before*.jpg` 和 `Saved/Optimized*.jpg`。只重烘某个分区可指定参数，如 `& $P Tools\surface_bake.py Berth Fabric`，完成后重新生成 Flight 图集、预过滤探针及校验清单。几何回归测试的参数应指向 e037beb 检出的 UE5 目录。

```powershell
& $B -b --factory-startup --python-exit-code 1 -P Tests\surface_regression.py -- D:\PreviousShip\UE5
```
