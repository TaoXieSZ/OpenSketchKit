# M5Stack + Switch 2 手绘设备图标

12 款 M5Stack 主控/整机和 Nintendo Switch 2，共 **13 枚图标**。沿用项目已选的铅笔风格：160 × 160 方形边框、浅色交叉排线、白色主体和黑色复描。设备本体采用正面、左右三分之四和轻俯视等差异化视角，并保留少量侧面厚度；外框和标签不旋转。每枚图标都有独立分组，轮廓、排线、细节和标签均为 Excalidraw 原生元素，可拆组修改。

![13 枚设备图标总览](./assets/icon-sheet.png)

## 下载

- **[Excalidraw 素材库](./output/m5stack-switch2.excalidrawlib)**：13 个独立条目，英文名，已分组。
- [可编辑总览画布](./output/icon-sheet.excalidraw) · [浏览与单个下载页](./output/index.html)
- [PNG 总览](./assets/icon-sheet.png) · [96 px 小图检查](./assets/icon-sheet-small.png) · [真实 Excalidraw 渲染](./assets/native-sheet.png)
- `assets/` 还包含每枚图标的 SVG 和 512 px PNG；`output/` 包含对应的单图标 `.excalidraw`。

在 Excalidraw 右上角打开 Library，通过菜单的 Open 导入 `.excalidrawlib`。取消分组后可修改单个笔触和标签。

## 覆盖范围

| 系列 | 图标 | 主要辨识特征 |
|---|---|---|
| Core | Core Basic、Core2、CoreS3 | 三枚实体按键 / 三个触控点 / 前置摄像头 |
| 电子墨水 | CoreInk、Paper | 方形小屏与侧拨盘 / 竖向大屏 |
| 便携 | StickC Plus2、Cardputer | 棒状竖屏 / 上部小屏与 56 键键盘 |
| 微型 | Atom Matrix、AtomS3、StampS3 | 5×5 点阵 / 微型彩屏 / 邮票形核心模块 |
| 专用终端 | Dial、Tab5 | 圆形旋钮屏 / 横向 5 英寸平板 |
| 掌机 | Switch 2 | 双侧 Joy-Con 2、左青右橙的摇杆细节 |

这里的“各个产品”指有独立外观辨识度的主控和整机代表款，不包含全部历史型号、颜色版本、Unit、Module、HAT、底座和配件。图标是简化视觉符号，不是尺寸图或产品结构图；按钮、针脚与焊盘只保留足以辨认的排布。

## 制作与来源

- 固定画风参考：`skills/handdraw-tech-icons/assets/style-reference.png`，只提取铅笔排线、白底主体和复描轮廓。
- 外观依据：[M5Stack 官方产品文档](https://docs.m5stack.com/en/products) 和 [Nintendo Switch 2 官方介绍](https://www.nintendo.com/us/gaming-systems/switch-2/features/)。逐产品 URL 见 `data/sources.json`。
- `data/briefs/` 保存 13 份精简规格；`data/image-prompts/` 是固定编译器生成的提示词归档。
- 实际画面由 [scripts/build.py](./scripts/build.py) 以确定性原生几何绘制，PNG 由 `rsvg-convert` 从同一几何导出；没有调用生成式图像模型，因此提示词不是本次 PNG 的生成记录。
- 这是非官方手绘改编，产品名称和原产品设计权利归相应权利人；未自动发布或上传到公共图库。

## 重建与验证

从仓库根目录执行：

```bash
for brief in device-icons/m5stack-switch2/data/briefs/*.json; do
  slug="$(basename "$brief" .json)"
  python3 skills/handdraw-tech-icons/scripts/compile_prompt.py \
    "$brief" --out "device-icons/m5stack-switch2/data/image-prompts/$slug.txt"
done
python3 device-icons/m5stack-switch2/scripts/build.py
node device-icons/m5stack-switch2/scripts/render.cjs
```

构建脚本使用 Python 标准库；PNG 导出需要本机 `rsvg-convert`。真实编辑器检查沿用仓库现有方式，需要已有 Codex Playwright 运行时和 Google Chrome。

已验证：

- 13 个素材条目、2,707 个原生 line/text 元素，无嵌入图片。
- 元素 ID 唯一、坐标有限、尺寸非负、分组完整、方形基准一致。
- Atom Matrix 为 25 个 LED 点，Cardputer 为 56 个按键，StampS3 两侧共 10 个简化焊盘。
- 约 96 px 缩图已逐项目视检查；真实 Excalidraw 网页加载后仍为 2,707 个元素，原生选择正常。

限制：浏览器工具无法接管 Excalidraw 的系统文件选择器，因此 `.excalidrawlib` 的点击导入和批量放置性能未实测；真实编辑器验证使用场景加载，不等同于素材库文件选择器导入。验证记录见 `data/validation.json` 和 `data/browser-validation.json`。
