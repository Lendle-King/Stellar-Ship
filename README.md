# Kestrel · 07 号生活舱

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

打开终端显示的地址，一般为 [localhost:5173](http://localhost:5173/)。首次启动需解压模型并编译着色器。若帧率偏低，可访问 [轻量模式](http://localhost:5173/?lite)，它关闭 SSAO2 和泛光，并限制渲染分辨率。

| 操作 | 功能 |
| --- | --- |
| 点击画面、移动鼠标 | 锁定指针，转动视角。浏览器禁止锁定时可尝试按住拖动 |
| W / A / S / D | 前进、左移、后退、右移 |
| Shift | 按住快走 |
| L | 日班与夜班照明切换 |
| R | 回到后舱门，面向舷窗 |
| Esc | 释放指针 |
| H | 切换未锁定时的界面提示 |

![夜班，浏览器实机截图](docs/dark.jpg)

![轻量模式，从观景台回望后舱门](docs/rear.jpg)

## 测试与发布

```sh
npm test
npm run build
npm run preview
```

测试在 Node 24 中检查 GLB 结构、顶点属性、仪表数据和通行边界。构建输出在 `dist/`，可整个目录放在静态 HTTP 服务下。Vite 使用相对路径，支持子目录部署。请勿双击打开 HTML。服务器应原样提供 `hab.bin`，不要将文件内的 gzip 标为 HTTP Content-Encoding，否则浏览器可能解压两次。

## 更改模型

使用已验证的 Blender 4.3.2（含 NumPy 和 glTF 导出器），将 blender 加入 PATH 后在仓库根目录执行以下命令。建议先提交本地修改，命令会重新生成两个 public 文件。

```sh
npm run assets
npm test
```

- [blender/hab.py](blender/hab.py) 使用米和 Z 向上坐标。通过 bmesh 生成带倒角的硬表面、异形接头、管线、软包和道具，按材质合批。用三种半径过滤 4 cm 体素遮挡场，在法线方向采样，写入顶点颜色。遮挡是静态近似，主要用于加强接缝层次。
- [public/hab.bin](public/hab.bin) 是 gzip 包装的标准 GLB，约 10.4 MiB。当前版本共 598,424 个三角形、17 个材质批次。用以下命令可取出 GLB 导入 Blender。
- [public/labels.json](public/labels.json) 保存标识和显示器的位置。修改布局请同步调整 [src/walk.ts](src/walk.ts) 中的平面碰撞范围。Blender 坐标 (x,y,z) 对应 Babylon 右手坐标 (x,z,-y)。
- [src/art.ts](src/art.ts) 生成可平铺的色彩与法线纹理、行星背景、设备标识和 4 Hz 模拟仪表。它们在运行时叠加，单独导入 GLB 时不会显示。
- [src/main.ts](src/main.ts) 加载资源并设置 PBR、分区灯光、SSAO2、Bloom、FXAA 和 ACES。

```sh
node -e "require('fs').writeFileSync('hab.glb',require('zlib').gunzipSync(require('fs').readFileSync('public/hab.bin')))"
```

## 样板间范围

本版面向桌面键鼠，采用固定眼高和沿家具轮廓滑动的碰撞检测。舱门关闭，铺位、柜门和仪表作为陈设。舷窗外为程序化远景。以 NASA Punk 为设计参考，几何及图形均由本项目生成。与大型商业游戏相比，独立资产的手绘磨损、织物细节、间接光与反射仍有差距。
