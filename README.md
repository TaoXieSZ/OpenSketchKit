# OpenSketchKit

**Hand-drawn icons and editable diagrams for humans and AI agents.**

为人和 AI Agent 打造的开源手绘图标与可编辑素材库：全部图标由 Excalidraw 原生元素组成，可拆组、改色，无嵌入位图。

- **[在线图库（GitHub Pages）](https://taoxiesz.github.io/OpenSketchKit/)**：中英文/缩写搜索，按素材集、画风、分类、配色筛选；一键复制原生元素到 Excalidraw，多选打包成自定义 `.excalidrawlib`，支持 SVG/PNG 下载与深色模式。
- **统一机器索引**：[`catalog/icons.json`](./catalog/icons.json)（由 [`scripts/build_catalog.py`](./scripts/build_catalog.py) 生成；索引只存元数据，原生元素按需从各素材库 `.excalidrawlib` 读取）。

## 给各 Agent 复用的 Skill

**[handdraw-tech-icons](./skills/handdraw-tech-icons/SKILL.md)**：先检索复用 OpenSketchKit 已有原生手绘图标并组合 Excalidraw 画板/素材包；对库里缺失的组件，再从组件定义提取语义生成简洁手绘 icon，包含固定参考图、图形词表和提示词编译器。

- [安装与检索复用说明](./skills/README.md) · [完整 Skill ZIP](./skills/output/handdraw-tech-icons.zip)
- [交互流程图](./icon-workflow/output/workflow.html) · [流程复盘与示例](./icon-workflow/README.md)

## 已选画风 · 铅笔手绘基础设施

CVM、CLB、DNS、COS、TKE 五个图标采用已确认的铅笔画风：正方形边框、彩色排线、白色主体与黑色复描轮廓（TKE 为本地新增）。可编辑版保留轮廓和配色，简化了原图的纸张颗粒。

![已确认的画风参考](./tencent-cloud/pencil-icons/assets/approved-reference.png)

- **[一键添加原版四款到 Excalidraw](https://excalidraw.com/#addLibrary=https%3A%2F%2Fraw.githubusercontent.com%2Fexcalidraw%2Fexcalidraw-libraries%2F7c5d88a1cc3944719a8cf91a6dab37af42a2d8cf%2Flibraries%2Ftaoxiesz%2Ftencent-cloud-pencil.excalidrawlib)**（上游固定版本，含 CVM/CLB/DNS/COS，不含本地新增 TKE）
- **[下载五款可编辑素材库（含 TKE）](./tencent-cloud/pencil-icons/output/pencil.excalidrawlib)**
- 官方图库收录：[申请 #2882](https://github.com/excalidraw/excalidraw-libraries/pull/2882) 已于 **2026-12-01 获新版 Marketplace 收录确认**（维护者 dwelle 回复接受，待新版 Excalidraw Marketplace 上线后公开展示；旧仓库 PR 不再合并）。
- [使用说明与实际 Excalidraw 渲染](./tencent-cloud/pencil-icons/README.md) · [可编辑对比画布](./tencent-cloud/pencil-icons/output/icon-sheet.excalidraw)

下方全量图库仍是早期版本，尚未套用这套新画风。

## 腾讯云铅笔图标 V2

20 枚原生可编辑图标，按计算、网络、存储与数据库、消息与监控、权限与安全分组。V2 单独导入，不替换上面的五款 V1。

![腾讯云铅笔图标 V2 预览](./tencent-cloud/pencil-icons-v2/Tencent-Cloud-Pencil-V2-preview.png)

- [下载 V2 素材库](./tencent-cloud/pencil-icons-v2/Tencent-Cloud-Pencil-V2.excalidrawlib) · [预览与使用说明](./tencent-cloud/pencil-icons-v2/README.md) · [交接与验收记录](./tencent-cloud/pencil-icons-v2/HANDOFF.md) · [在线浏览 V2](https://taoxiesz.github.io/OpenSketchKit/?collection=tencent-pencil-v2)

## 设备图标 · M5Stack + Switch 2

12 款 M5Stack 主控/整机与 Nintendo Switch 2，共 13 枚原生可编辑图标，沿用方形边框、彩色铅笔排线、白色主体与黑色复描。

![M5Stack 与 Switch 2 手绘图标](./device-icons/m5stack-switch2/assets/icon-sheet.png)

- **[下载 13 款可编辑素材库](./device-icons/m5stack-switch2/output/m5stack-switch2.excalidrawlib)**
- [使用说明与验证记录](./device-icons/m5stack-switch2/README.md) · [可编辑总览画布](./device-icons/m5stack-switch2/output/icon-sheet.excalidraw) · [单个图标下载页](./device-icons/m5stack-switch2/output/index.html)

## 游戏图标 · NS / Switch 2

火焰纹章：风花雪月、火焰之纹章：万缕千丝、塞尔达、马里奥、动森、宝可梦、斯普拉遁等 13 款 NS / Switch 2 游戏，以简化象征物而非封面缩略图绘制，保留不同倾角与原生可编辑线条。

![NS / Switch 2 游戏手绘图标](./game-icons/switch-classics/assets/icon-sheet.png)

- **[下载 13 款游戏素材库](./game-icons/switch-classics/output/switch-classics.excalidrawlib)**
- [使用说明与验证记录](./game-icons/switch-classics/README.md) · [可编辑总览画布](./game-icons/switch-classics/output/icon-sheet.excalidraw) · [单个图标下载页](./game-icons/switch-classics/output/index.html)

## 软件图标 · OBS Studio

OBS Studio 三瓣旋涡标志的铅笔手绘改编，使用浅灰叶片、靛蓝灰排线和原生可编辑轮廓。

![OBS Studio 手绘图标](./software-icons/obs-studio/assets/obs-studio.png)

- **[下载 OBS Studio 素材库](./software-icons/obs-studio/output/obs-studio.excalidrawlib)**
- [使用说明与验证记录](./software-icons/obs-studio/README.md) · [可编辑画布](./software-icons/obs-studio/output/obs-studio.excalidraw)

## AI 图标 · 助手与模型

ChatGPT、Claude、Kimi、DeepSeek、Gemini、Grok、Copilot、Meta AI、通义千问、豆包、腾讯元宝和 Perplexity，共 12 枚原生手绘图标。基于固定版本单色品牌轮廓改编，无嵌入位图。

![AI 助手与模型手绘图标](./ai-icons/assistants/assets/icon-sheet.png)

- **[下载 12 款 AI 素材库](./ai-icons/assistants/output/ai-assistants.excalidrawlib)**
- [使用说明与验证记录](./ai-icons/assistants/README.md) · [可编辑总览画布](./ai-icons/assistants/output/icon-sheet.excalidraw) · [单个图标下载页](./ai-icons/assistants/output/index.html)

## 腾讯云 · 455 款

根据官方资源包绘制，覆盖 896 个中英文源文件；包含蓝色、黑白两套，共 910 个素材项，按 13 类整理。

![腾讯云图标预览](./tencent-cloud/assets/all-contact-sheet.png)

- **[完整下载包（约 36 MB）](./tencent-cloud/output/tencent-cloud-handdrawn.zip)**
- [使用说明与分类下载](./tencent-cloud/README.md)
- [蓝色全量库](./tencent-cloud/output/all/tencent-cloud-all-blue.excalidrawlib) · [黑白全量库](./tencent-cloud/output/all/tencent-cloud-all-mono.excalidrawlib)
- [预览页源文件](./tencent-cloud/output/index.html)：下载包解压后，用浏览器打开该文件，可搜索中文名称、英文别名和 COS/CVM 等缩写。

建议按类别导入，避免一次载入整个素材库。文件结构、来源覆盖与抽样 Excalidraw 渲染已验证；全量文件导入性能尚未实测。

这是非官方手绘改编；品牌和原始图标的权利归相应权利人。制作过程、固定来源版本与验证记录见主题说明。

## 许可与来源说明

- 原创代码与几何生成脚本：[`LICENSE`](./LICENSE)（MIT，不含第三方商标与官方图标的再授权）。
- 第三方来源、Lobe Icons MIT 声明、腾讯云官方素材与品牌权利边界：[`NOTICE.md`](./NOTICE.md)。

## 本地开发、校验与发布

```bash
# 生成/校验统一图标索引（stdlib）
python3 scripts/build_catalog.py
python3 scripts/verify_catalog.py

# 生成静态在线图库到 _site/，本地预览
python3 scripts/assemble_site.py
python3 -m http.server 8000 -d _site

# 仓库结构、原生素材库、README 链接与隐私护栏
python3 .github/scripts/verify_repo.py
```

`.github/workflows/verify.yml` 在每次推送和 PR 上执行上述结构检查、ZIP 与 Skill 打包一致性、Skill 搜索/组合测试和图库单元测试。`.github/workflows/pages.yml` 在推送到 `main` 时构建并发布 GitHub Pages（仓库 Pages 来源需选择 **GitHub Actions**）。`infra-icons/` 与 `.omr/` 属于本地未公开内容，已在 `.gitignore` 排除并由 CI 拦截。
