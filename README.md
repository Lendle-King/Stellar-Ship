# Kestrel · 07 号生活舱

## UE5 · Windows 第一人称样板间

[本地运行与打包](UE5/README.md) · [项目文件](UE5/StellarShip.uproject) · [Windows 脚本](UE5/Deploy.ps1)

从 V2 导出了烘焙后的舱体、观测窗与独立屏幕。首次启动请在 UE5 目录依次运行 `.\Deploy.ps1 Test` 和 `.\Deploy.ps1 Play`，由 Unreal Engine 5.6.x 生成关卡。当前提供 C++ 源码和导入数据，尚未在 Windows 下完成 UE 编译与打包验证。原版网页命令仍启动 V1。

![导出的 FBX 和贴图在 Blender 中读回后的全景](UE5/Proof/ReadbackHero.jpg)

## V2 单人生活舱 · Blender 样板间

[下载独立场景 Kestrel.blend](https://raw.githubusercontent.com/Lendle-King/Stellar-Ship/V2/v2/Kestrel.blend) · [八机位预览、前后对照与离线重建](v2/README.md)

![V2 主视角，Blender Cycles 渲染](v2/preview/Hero.jpg)

在 Blender 4.3.2 中打开场景，按 F12 查看默认主机位。[从工作台看卧铺](v2/preview/Cabin.jpg) · [从床边看工作台](v2/preview/DeskView.jpg) · [后舱门](v2/preview/Return.jpg)

V2 的建模脚本和素材位于 `v2/`。下方的网页启动命令仍运行原版。

## V1 · Babylon.js 漫游

约 8 × 5 × 3 米的原创轨道生活舱，使用 Blender Python 生成，Babylon.js、TypeScript 和 Vite 实时渲染。玩家从后舱门出发，左边是四个独立铺位，右边是配餐台和储物区，前方是观景舷窗与轨道监视器。

![日班，浏览器实机截图](docs/day.jpg)

## 启动

推荐 Node.js 24、npm 和支持 WebGL 2 及 DecompressionStream 的现代桌面浏览器。仓库已包含生成好的模型，运行无需 Blender 或外部素材服务。

```sh
git clone https://github.com/Lendle-King/Stellar-Ship.git
cd Stellar-Ship
npm ci
npm run dev
```

打开终端显示的地址，一般为 [localhost:5173](http://localhost:5173/)。首次启动需解压模型并编译着色器。若帧率偏低，可访问 [轻量模式](http://localhost:5173/?lite)。也可使用 [实时统计](http://localhost:5173/?stats) 或组合使用 `?lite&stats`。

| 操作 | 功能 |
| --- | --- |
| 点击画面、移动鼠标 | 锁定指针，转动视角。浏览器禁止锁定时可尝试按住拖动 |
| W / A / S / D | 前进、左移、后退、右移 |
| Shift | 按住快走 |
| L | 日班与夜班照明切换 |
| R | 回到后舱门，面向舷窗 |
| Esc | 释放指针 |
| H | 切换未锁定时的界面提示 |
| P | 实时显示实际绘制帧率、绘制调用数、分辨率与帧率上限 |

![夜班，浏览器实机截图](docs/dark.jpg)

![配餐台与舷窗](docs/galley.jpg)

## 画质与负载

| 设置 | 默认 | 轻量模式 |
| --- | --- | --- |
| 最高内部分辨率 | 1920 × 1080 | 1366 × 768 |
| 实际模型三角形数 | 598,424 | 504,019 |
| 活动帧率上限 | 60 | 30 |
| Cycles 静态漫反射 | 2048² | 2048² |
| 预过滤 HDR 探针 | 舱尾、中央、观景台 | 仅中央 |
| PBR 颜色、粗糙度、金属度与遮蔽 | 开启 | 开启 |
| 微表面法线、泛光 | 开启 | 关闭 |
| 仪表纹理 | 1024 × 512 | 512 × 256 |

两档都不运行实时路径追踪、反射探针重绘或全屏 SSAO。超过 2.5 秒无输入且没有按键按下时上限降为 12 FPS，页面隐藏后跳过场景绘制。帧率上限是节能策略，实际帧率与显卡、分辨率、浏览器和硬件加速状态有关。第一人称步速按实际渲染间隔计算。

## 测试与发布

```sh
npm test
npm run build
npm run preview
```

测试检查 GLB、第二套 UV、通行范围、材质纹理、光照图以及每个 ENV 文件的六个面和各级 mip。构建后把整个 `dist/` 放到 HTTP 服务即可。部署时要允许加载 `public` 下的三个 **Babylon 二进制环境贴图**（aft.env、mid.env、bow.env）。`hab.bin` 和 `lite.bin` 是内部 gzip 包装的 GLB，原样提供，不要额外标成 HTTP Content-Encoding gzip。

## 重建离线资产

仅修改素材时需要。安装 Blender 4.3.2，确认 `blender` 位于 PATH，并在仓库根目录运行下列命令。烘焙阶段需要较长时间，默认用 7 个 CPU 线程。生成结果会覆盖 public 中的对应文件。中间 EXR、原始辐照数据与图块边界留在 tmp，均不上传。

```sh
npm run assets
npm test
```

| 命令 | 输入与输出 |
| --- | --- |
| `npm run assets:gi` | [舱体](blender/hab.py) 与 [光照](blender/lighting.py) 生成 GLB、标识位置、光照贴图、三个 EXR 和探针位置 |
| `npm run assets:lite` | [轻量模型](blender/lite.py) 从完整 GLB 剔除对整个漫游范围始终背向的三角形。更改眼高或通行范围后需要同步调整 lo 和 hi 并重新执行 |
| `npm run assets:probes` | [探针处理](blender/probes.py) 读取上一阶段的 EXR，生成三个 Babylon ENV v2 文件 |
| `npm run assets:pbr` | [表面生成器](blender/surfaces.py) 独立生成 4 套可平铺的颜色、切线法线和 ORM 贴图 |

完整的 `assets` 命令按表中顺序执行。想缩短试烘时间可先降低采样数，例如在 Bash 中执行 `SPP=8 npm run assets:gi`。默认设置为 40 次采样、最多 4 次漫反射反弹。若修改几何或灯光，应一并重建光照、轻量模型和反射。用以下命令可将模型解包为标准 GLB。

```sh
node -e "require('fs').writeFileSync('hab.glb',require('zlib').gunzipSync(require('fs').readFileSync('public/hab.bin')))"
```

## 场景实现与取舍

- 约 59.8 万个三角形按材质和反射区合成 48 批。Blender 使用米、Z 向上，Babylon 使用右手坐标 (x,z,-y)。改布局时也要同步更新 [漫游边界](src/walk.ts) 和 [标识与接触阴影](src/art.ts)。
- UV0 用于搪漆、拉丝金属、织物和压纹地板。ORM 的红、绿、蓝通道分别调制遮蔽、粗糙度和金属度。UV1 对应 4,452 个主表面图块，约 37 像素/米。Cycles 将含表面颜色的直接与间接漫反射烘入独立贴图。每个图块独立降噪并扩展边界。细小紧固件和窄边保留顶点遮蔽与实时补光。
- 三个 1024 × 512 线性 HDR 全景经离线 GGX 预过滤，存为每面 256² 的 RGBD 立方体贴图，含 9 级 mip。[材质绑定](src/lighting.ts) 对每组物体选择一个盒投影探针，保留随观察方向变化的反射。实时灯光采用半球光和两个局部补光，后处理使用 ACES 与 FXAA。
- 局部探针是固定采集结果，物件跨区时不做多探针混合。窗外程序化行星及动态图表仅在浏览器中绘制，不会实时出现在探针中。夜班通过衰减同一套光照与反射并调整灯具实现。运行时的纹理和程序化效果需要在网页中查看。
- 本版针对键鼠漫游，固定眼高，舱门与柜体为静态陈设。[帧率控制](src/performance.ts) 可单独调整。视觉目标是原创的工业风生活舱，采用近似静态光照，尚未在不同桌面独显、集显上完成基准测试。
