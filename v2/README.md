# Kestrel 07 · 单人轨道生活舱

[下载 Kestrel.blend](https://raw.githubusercontent.com/Lendle-King/Stellar-Ship/V2/v2/Kestrel.blend)（约 9.6 MiB）。直接用 Blender 4.3.2 打开，按 **F12** 渲染。场景内已打包纹理、道具和窗外背景，单独下载即可使用。初始视口为实体预览，切换到渲染模式才能看到真实光照。

![从舱门望向左侧卧铺、右侧工作台与尽端观景窗](preview/Hero.jpg)

| [Cabin · 从工作台看卧铺](preview/Cabin.jpg) | [DeskView · 从床边看工作台](preview/DeskView.jpg) |
| --- | --- |
| ![阅读灯、卧铺和观测窗](preview/Cabin.jpg) | ![书桌、生活记录终端及远处的地球](preview/DeskView.jpg) |
| [Rest · 休息区](preview/Rest.jpg) | [Studio · 工作区](preview/Studio.jpg) |
| ![床头阅读灯、帘布和被褥](preview/Rest.jpg) | ![桌面、桌灯和终端](preview/Studio.jpg) |
| [Lookout · 观景区](preview/Lookout.jpg) | [Materials · 桌面细节](preview/Materials.jpg) |
| ![三片窗与观景长椅](preview/Lookout.jpg) | ![杯体、键盘与纸张](preview/Materials.jpg) |

### [Return · 从观景舱回望后舱门](preview/Return.jpg)

![后舱门、管线、储物箱和应急柜](preview/Return.jpg)

## 同机位对照

以下三组保留了[首版 V2](https://github.com/Lendle-King/Stellar-Ship/tree/595a33914c99c62509fdd22bf315c1835bf9d910/v2) 的相机位置、朝向与焦距。可以对照舱门收边、床品轮廓、显示器支架与桌面细节。两次渲染的构件和灯光都有变化。

| 首版 V2 | 本次精修 |
| --- | --- |
| ![首版主视角](https://raw.githubusercontent.com/Lendle-King/Stellar-Ship/595a33914c99c62509fdd22bf315c1835bf9d910/v2/preview/Hero.jpg) | ![精修主视角](preview/Hero.jpg) |
| ![首版床铺](https://raw.githubusercontent.com/Lendle-King/Stellar-Ship/595a33914c99c62509fdd22bf315c1835bf9d910/v2/preview/Rest.jpg) | ![精修床铺](preview/Rest.jpg) |
| ![首版工作台](https://raw.githubusercontent.com/Lendle-King/Stellar-Ship/595a33914c99c62509fdd22bf315c1835bf9d910/v2/preview/Studio.jpg) | ![精修工作台](preview/Studio.jpg) |

## 场景设计

主机位从后舱门向前看。卧铺和工作台分居左右，舱门扶手标出生活区与观景区的分界。观景座位压低到窗台下方，坐下也能看见地平线。工作区和卧铺分别用局部灯光，地球一侧的冷光补亮中间通道。

在大纲中选中相机，鼠标移回 3D 视图后按 Ctrl + 数字小键盘 0 切换活动相机。默认 Hero 为 1920 × 1080，Cycles 上限 64 采样。以下是便于直接编辑的集合。

| Blender 集合 | 可以调整的内容 |
| --- | --- |
| Portal、Structure、Airlock | 密封框、止动件、压力表、门槛导轨、后舱双扇门、设备管线 |
| Bunk、Linen、Personal | 靠枕、盖被、阅读灯、床头时钟、拉链袋 |
| Station、Display、Fieldwork、Garden | 圆角桌沿、显示器支臂、线缆、手账图样、明信片、耳机、垂藤 |
| Window、Bench、Observation | 梯形窗框、压条、座椅、双筒镜及腕带 |
| Orbit、Rig | 地球曲面、星点、八个机位及照明 |

窗景以缩尺球面片承载程序化云海，边沿向外延伸出大气辉光。星点置于更远处，移动视点时可见层次变化。几何范围针对室内机位，飞出舱外会看到边界。舱门、仪表及支臂均为静态模型。本次沿用原有舱体表面处理，未专门制作磨损和污渍，尚未接入 UE5 或网页运行时。

## 终端数据

[log.example.json](log.example.json) 是公开的演示记录。显示器按文件内容绘制目标条和两周专注时间。要预览自己的数字，在仓库外复制该文件并修改，然后为构建命令指定路径（Bash）。

```sh
KESTREL_LOG="$HOME/kestrel-log.json" blender -b --factory-startup --python-exit-code 1 -P v2/build.py
```

- `day` 和 `time` 使用字符串，示例中的时间按 UTC 显示。`goals` 有五行，每行依次为不超过 12 个 ASCII 字符的名称、已完成分钟数和目标分钟数。
- `focus_minutes` 为按时间从早到晚排列的 14 个整数，范围 0 到 1440。图表显示最后一天的数值，目标条最多填满一格。
- 数据在构建时读入，更新后需重建。**个人数据会出现在生成的场景与预览图中。** 发布前请用示例文件重新构建并重新渲染。

## 离线重建

在仓库根目录执行，确保命令行能找到官方 Blender 4.3.2。构建仅需 `v2/` 中的 Python 脚本、`room.json`、`log.example.json` 和 `assets/`，使用 Blender 内置 Python 与 NumPy。**构建会覆盖 v2/Kestrel.blend，渲染会覆盖同名预览。** 手工修改的场景请先另存。

```sh
blender -b --factory-startup --python-exit-code 1 -P v2/build.py
blender -b v2/Kestrel.blend --python-exit-code 1 -P v2/verify.py
blender -b v2/Kestrel.blend --python-exit-code 1 -P v2/render.py -- Hero Cabin DeskView Return Rest Studio Lookout Materials
```

默认批量渲染为 1280 × 720、32 采样，输出至 [preview](preview/)。以下为仓库预览使用的参数（Bash）。未编入 OpenImageDenoise 的 Blender 发行版可给渲染命令加上 `DENOISE=0`。

```sh
WIDTH=1600 SPP=32 blender -b v2/Kestrel.blend --python-exit-code 1 -P v2/render.py -- Hero
WIDTH=1088 SPP=18 blender -b v2/Kestrel.blend --python-exit-code 1 -P v2/render.py -- Cabin Return Lookout Studio Rest Materials DeskView
```

[验证记录](verification.json) 包含打包文件及预览的 SHA-256。八张预览来自移到空目录的独立场景副本。另在干净目录离线重建并重新打开，两个版本的 `verify.py` 统计一致。脚本检查相机、灯光、集合、道具、纹理打包、顶点及变换有效性，成功时输出 `KESTREL_PASS`。578,553 个三角形是视口求值统计，不能据此推断游戏帧率。重新保存的文件哈希可能不同。

## 调整与再生成

[room.json](room.json) 控制约 4.6 × 6.7 × 2.85 米的舱体、主相机、台面和床铺基准、随机种子与六盏主灯。每行灯光数据依次为名称、位置、目标点、宽、高、功率 W、预留流明值、参考色温 K。脚本按色温区间设置 RGB，另生成两盏脚边灯。部分家具、布料碰撞体及道具采用固定坐标，大改尺寸后需同步调整 [build.py](build.py) 与 [cloth.py](cloth.py)，并更新验证脚本中的默认尺寸断言。

床上盖被来自 Blender 布料模拟，固定靠墙边缘，启用床垫碰撞和自碰撞。默认读取第 32 帧的顶点缓存 [quilt32.npz](assets/quilt32.npz)，再平滑局部抖动、塑造被头翻折，并增加厚度。要改变垂坠形态，可调整 [cloth.py](cloth.py) 后运行下列命令，再重新构建。不同解算环境可能产生略有差异的褶皱。

```sh
blender -b --factory-startup --python-exit-code 1 -P v2/cloth.py
```

## 外部素材与许可

| 素材 | 实际用途 | 许可 |
| --- | --- | --- |
| [Shapespark Textiles](https://github.com/shapespark/shapespark-assets/tree/0e55e42306dfa8d173c134094e019dc7ceb65b36/shapespark-textiles-set) | 选取 pillow_01、pillow_03、curtain_01、blanket_01，重做枕头、帘布及长椅搭毯的材质 | CC0 |
| Poly Haven [Potted Plant 04](https://polyhaven.com/a/potted_plant_04) 和 [Office Notepads](https://polyhaven.com/a/office_notepads) | 搁板盆栽和桌面纸品，保留 1K 贴图 | [CC0](https://polyhaven.com/license) |
| Poly Haven [Wool Boucle](https://polyhaven.com/a/wool_boucle) 和 [Cotton Jersey](https://polyhaven.com/a/cotton_jersey) | 织物色彩与微表面细节 | [CC0](https://polyhaven.com/license) |
| ambientCG [Metal011](https://ambientcg.com/view?id=Metal011) | 粗糙度变化和细微凹凸 | [CC0](https://docs.ambientcg.com/license/) |

[来源清单](sources.json) 记录原始下载链接、字节数和 SHA-256。仓库只保留选取的模型库、三张材质输入图及盖被缓存。若需重新筛选原始模型，将清单文件按键名保存到 `v2/sources/`，保留 `textures/` 子目录，核对 SHA-256 后运行下列命令更新 `assets/library.blend`。两张织物 JPG 可从 `sources/textures/` 同名复制到 `assets/`，金属贴图取自 `metal.zip` 内的 `Metal011_1K-PNG_Roughness.png`，另存为 `assets/metal.png`。日常重建可跳过这一步。

```sh
blender -b --factory-startup --python-exit-code 1 -P v2/prepare.py
```
