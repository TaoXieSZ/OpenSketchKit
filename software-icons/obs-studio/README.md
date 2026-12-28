# OBS Studio 手绘图标

以 OBS Studio 经典的三瓣旋涡标志绘制。160 × 160 方形边框、靛蓝灰铅笔排线、浅灰叶片、自然黑色复描；三片叶片和中心留白均为原生可编辑线条，不含嵌入位图。

![OBS Studio 手绘图标](./assets/obs-studio.png)

## 文件

- **[Excalidraw 素材库](./output/obs-studio.excalidrawlib)**
- [单个可编辑画布](./output/obs-studio.excalidraw) · [本地预览页](./output/index.html)
- [SVG](./assets/obs-studio.svg) · [512 px PNG](./assets/obs-studio.png) · [真实 Excalidraw 渲染](./assets/native-obs-studio.png)

在 Excalidraw 的 Library 面板中通过 ⋯ → Open 导入 `.excalidrawlib`。取消分组后可修改叶片、排线和标签。

## 制作与验证

外观依据 [OBS 官方网站](https://obsproject.com/) 与 [OBS Studio 标志参考](https://commons.wikimedia.org/wiki/File:OBS_Studio_logo.png)，画风沿用项目的铅笔参考。`data/brief.json` 保存图标规格，`data/image-prompt.txt` 为编译提示词；实际画面由 `scripts/build.py` 和 `scripts/pencil.py` 以确定性几何绘制，PNG 由 `rsvg-convert` 导出。

从仓库根目录重建：

```bash
python3 skills/handdraw-tech-icons/scripts/compile_prompt.py \
  software-icons/obs-studio/data/brief.json \
  --out software-icons/obs-studio/data/image-prompt.txt
python3 software-icons/obs-studio/scripts/build.py
node software-icons/obs-studio/scripts/render.cjs
```

已验证：1 个素材条目、3 片独立叶片、179 个原生 line/text 元素；ID 唯一、分组完整、无嵌入图片。真实 Excalidraw 场景加载和原生选择正常。系统文件选择器导入未实测。

这是非官方手绘改编。OBS、OBS Studio 和原标志权利归相应权利人；未提交至 Excalidraw 官方图库。第三方来源说明见 [`NOTICE.md`](../../NOTICE.md)。
