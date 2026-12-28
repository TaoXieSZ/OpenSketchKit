# AI 助手与模型品牌手绘图标

12 个 AI 助手 / 模型品牌的铅笔手绘改编：ChatGPT、Claude、Kimi、DeepSeek、Gemini、Grok、Copilot、Meta AI、通义千问、豆包、腾讯元宝和 Perplexity。使用固定版本的单色品牌轮廓，保留方形边框、彩色铅笔排线、白色主体和自然黑色复描。每枚图标独立分组，无嵌入位图。

![12 个 AI 品牌手绘图标](./assets/icon-sheet.png)

## 下载与导入

- **[Excalidraw 素材库](./output/ai-assistants.excalidrawlib)**：12 个独立英文条目。
- [可编辑总览画布](./output/icon-sheet.excalidraw) · [浏览与单个下载页](./output/index.html)
- [PNG 总览](./assets/icon-sheet.png) · [小图检查](./assets/icon-sheet-small.png) · [真实 Excalidraw 渲染](./assets/native-sheet.png)
- `assets/` 包含每枚图标的 SVG 和 512 px PNG；`output/` 包含对应的单图标 `.excalidraw`。

在 Excalidraw 的 Library 面板中通过 ⋯ → Open 导入 `.excalidrawlib`。取消分组后可修改轮廓、排线和标签。

## 来源与制作

- 单色 SVG 来源：[Lobe Icons](https://github.com/lobehub/lobe-icons)，固定提交 [ea434b96](https://github.com/lobehub/lobe-icons/commit/ea434b96e75813517b377825e01c0df61dee8836)。源包许可证为 MIT；品牌名称与标志权利仍归各权利人。
- 原始 SVG 保存在 `assets/source-svg/`，逐品牌官方网址和来源映射见 `data/sources.json`。
- 固定画风参考：`skills/handdraw-tech-icons/assets/style-reference.png`。
- `data/briefs/` 保存图标规格；`data/image-prompts/` 是固定编译器生成的提示词归档。
- 实际画面由 `scripts/build.py` 将来源轮廓简化、缩放并转换为原生线条，PNG 由 `rsvg-convert` 导出；没有调用生成式图像模型。

## 重建与验证

从仓库根目录执行：

```bash
for brief in ai-icons/assistants/data/briefs/*.json; do
  slug="$(basename "$brief" .json)"
  python3 skills/handdraw-tech-icons/scripts/compile_prompt.py \
    "$brief" --out "ai-icons/assistants/data/image-prompts/$slug.txt"
done
python3 ai-icons/assistants/scripts/build.py
node ai-icons/assistants/scripts/render.cjs
```

`build.py` 依赖 numpy、Pillow、contourpy 和本机 `rsvg-convert`；`render.cjs` 的真实编辑器检查依赖 Playwright 和 Google Chrome（脚本内引用了本机运行时路径，其他机器需按本机环境调整）。

已验证：12 个素材条目、2,058 个原生 line/text 元素；ID 唯一、坐标有限、分组完整、无嵌入图片。来源轮廓还原检查最低 IoU 为 0.96729，该数值衡量几何保留，不代表美观评分。小图已逐项目视检查，真实 Excalidraw 加载后仍为 2,058 个元素，原生选择正常。

限制：`.excalidrawlib` 的系统文件选择器导入与批量放置性能未实测；编辑器验证使用场景加载。记录见 `data/validation.json` 和 `data/browser-validation.json`。

这是非官方手绘改编；品牌名称与标志权利归各权利人，未提交至 Excalidraw 官方图库。第三方来源许可见 [`NOTICE.md`](../../NOTICE.md)。
