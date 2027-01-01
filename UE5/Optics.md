# Kestrel 07 · 漫游金属与舱内导光

[四秒左右对照视频](Proof/MetalWalk.mp4)　[入口](Proof/FlightHero.jpg)　[舱门](Proof/FlightAft.jpg)　[工作台](Proof/FlightOffice.jpg)　[卧铺](Proof/FlightBed.jpg)　[柜体](Proof/FlightLockers.jpg)　[观景舱](Proof/FlightBridge.jpg)　[回望](Proof/FlightRear.jpg)

左边为 [95e1795](https://github.com/Lendle-King/Stellar-Ship/commit/95e1795096d6c2e8ec002babb864f1e3d5315bd1)，右边为本次更新。前 48 帧横移观察扶手，后 48 帧从入口向前走。下图两侧使用**相同的新舱内配色**，只切换金属着色。重点观察扶手顶端和右侧的反射线。

![左侧静态金属，右侧随视角变化](Proof/StaticRail.jpg)

## 在 Windows 上验收

关闭已有的编辑器和游戏。更新分支后在 UE5 目录执行。使用 UE 5.6.x、VS 2022 和仓库内的成品即可。部署指纹包含材质模式和 88 个输入文件的两份清单，切换模式会自动重新导入。

~~~powershell
.\Deploy.ps1 Check
.\Deploy.ps1 Test
.\Deploy.ps1 Play -Stats
~~~

导入日志应有 `KESTREL view-dependent metal: True` 和 `KESTREL_IMPORT_PASS`。检查 `Saved/Logs/StellarShip.log` 中是否有 Failed to compile Material、Default Material、LogShaderCompilers 错误，尤其是 M_Live_ 开头的五个材质。走到工作台左侧扶手，从左右两边观察，确认反射移动、圆管没有法线断层、转动后静止缓存不会停在旧视角。再看舱门锁、床头灯和杯沿，确认没有过曝、闪烁或明显的 LOD 跳变。

退出游戏后，按需执行两组测试。每轮完成后再启动下一轮，保持前台、相同原生分辨率和电源模式，关闭录屏。首次运行会准备资源，建议预热后各交替记录至少三轮。

~~~powershell
.\Compare.ps1 -StaticControl -Width 1920 -Height 1080
.\Compare.ps1 -StaticControl -Width 1920 -Height 1080 -Reverse
.\Compare.ps1 -BeforeOptics -Width 1920 -Height 1080
.\Compare.ps1 -BeforeOptics -Width 1920 -Height 1080 -Reverse
~~~

| 对照 | Base | Optimized | 输出位置 |
| --- | --- | --- | --- |
| StaticControl | 新场景关闭动态金属，恢复原细纹路径 | 同场景开启动态金属 | Saved/Compare/StaticControl |
| BeforeOptics | 固定的 95e1795，包括原始分组和装饰 | 完整新版 | Saved/Compare/Optics |

每轮时间戳目录内查看 Summary.csv。先比较 Walk 和 Pan 的 GPUP50ms、GPUP95ms 和 FrameP95ms，再检查 Entry、Terminal 和 Vista 的 CachePct、VistaPct。GPU 列缺失时用 Unreal Insights 打开同目录的 utrace，N/A 不代表零。建议把 Walk、Pan 的 GPU P95 增量 0.2 ms 作为第一轮目标，若差异落在重复测试波动内，先增加轮数。用 `stat streaming` 和 `stat RHI` 检查纹理及绘制负担。这里没有 Windows UE 或 GPU 实测数据。

用 `.\Deploy.ps1 Play -StaticMetal -Stats` 可单独体验静态版，保留新版配色。需要打包该模式时也要传 `-StaticMetal`。普通 `.\Deploy.ps1 Package` 会切回动态版。静态模式不会创建 Custom 节点，可作为驱动或着色器兼容问题的回退路径。

## 着色与开销

- [表面处理](Tools/flight_finish.py) 沿用已有的 CC0 离线材质、光照和 UV 边界。以世界坐标生成石墨蓝设备框、舱门标识、地板导向线和冰蓝灯带，保留卧铺暖色区域。七张同尺寸图集替换相应底图，Fabric 沿用原图。装饰不需要额外网格、贴花或灯光。旧图集留在源码树中，方便回归。
- [金属分组](Tools/metal_groups.py) 按 V2 对象和材质挑选。四组闭合硬表面各复用两个已有批次，另有独立的双面扶手。44° 以上的硬边保留分离法线。5 组共 51,208 个 LOD0 三角形，约占 9.72%。分组扩大了部分包围盒，可能影响视锥剔除和自动 LOD。三角形比例不能推算实际像素成本。
- [预过滤](Tools/prefilter.py) 读取新舱内五个位置的 1024×512 全景，每个方向最多 256 次 GGX 重要性采样，每区只烘一档粗糙度。结果保存为 128² 八面体方向图，带一像素边带。原照明已在图集中压缩，烘焙时对明亮区域做艺术性增强。采样按 sRGB 解码后恢复四倍线性范围。五张 BC7 无 mip 纹理的理论块数据合计 80 KiB，未计资源对齐、描述符和引擎开销。
- [UE 导入](Tools/assemble.py) 将 [参数](Optimized/Flight/Optics.json) 和 [HLSL 模板](Optimized/Flight/Metal.ush) 组装为 Unlit 材质。每个可见金属像素用世界法线和视向计算反射方向，取一次所在区域的环境图，以五次方 Fresnel 权重调节边缘。解析高光由反射方向与该区虚拟光源方向的夹角及距离决定，随相机移动。没有每帧 CPU 更新、实时探针捕获、SSR、Lumen 或新增投影灯。
- AirlockBody1、BerthBody1、PortalBody1 将原平铺细纹采样换成反射采样，微细纹理会有取舍。DetailsBody1、PortalThin0 各多一次纹理采样。五组均增加像素计算。其余 27 组沿用原采样路径。静止缓存、固定观景裁剪、终端、原生分辨率和帧率策略未变。
- 适用于固定布局。每区一个环境，无法实时反映玩家、动态终端和移动物体，也没有精确近场视差、遮挡检测或逐像素粗糙度。调换家具、改变光带或修改粗糙度后需重新烘焙。调整虚拟灯位置和颜色只需更新参数、清单并重导。坐标为 Blender 米制，导入时交换 X 和 Y 并转换到厘米。

## 已做的验证与复现

1. Blender 4.3.2 读回 FBX，原版和新版的 32 组、526,660 个 LOD0 三角形保持一致。按材质族对面排序后，有序角点位置、绕序及两套已有 UV 完全一致。固定观景只保留 Orbit 与 Stars。
2. Cycles 渲染 14 个新版机位和左右对比视频，使用相同的曝光与镜头。重新分组后以旧材质复现 96 帧，JPEG 解码像素与旧 FBX 版本逐帧相同。另以新配色关闭动态金属作对照，跟踪扶手上 11 个固定位置在前 48 帧的灰度。各点时序标准差的中位数从 0.76 变为 5.76（8 位灰度）。这只验证高光具有视角响应。预览使用 [Cycles 对应节点](Tools/metal_preview.py)，没有模拟 UE 的 BC7、抗锯齿、远景简化和实际显示色调。
3. 五个参数组合通过 glslang 独立片元编译，验证八面体投影、恒定辐亮度和坐标方向。独立 C++ 逻辑测试、88 项文件校验和 PowerShell 模拟正反顺序切换通过。仍需 UE 材质导入、Windows 编译、打包和 GPU 测试。

开发者使用 [原材质复现环境](Surfaces.md#开发者复现) 中的 $P、$B，先准备原图集、Saved/Materials 及 raster 缓存。下列命令会改写生成文件，请在干净工作副本内运行。

~~~powershell
& $P Tools\metal_groups.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\optimize.py -- --metal-only
& $P Tools\flight_finish.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --flight-probes
& $P Tools\prefilter.py
& $P Tools\surface_manifest.py
.\Deploy.ps1 Check
& $P Tests\optics_test.py
& $B -b --factory-startup --python-exit-code 1 -P Tests\surface_regression.py -- D:\PreviousShip\UE5
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --previous --walk
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --static --walk
& $B -b --factory-startup --python-exit-code 1 -P Tools\check_optimized.py -- --walk
& $P Tests\track_rail.py
~~~

PreviousShip 指向检出 95e1795 的工作副本。安装 glslang 后可为 optics_test.py 加 `--compiler glslangValidator`。静帧可用 `-- --only Rail Hero` 只生成两个机位，`-- --static --only Rail` 单独写入 StaticRail.jpg。三组序列分别输出到 Saved/WalkBefore、WalkStatic、WalkAfter，每秒 24 帧。
