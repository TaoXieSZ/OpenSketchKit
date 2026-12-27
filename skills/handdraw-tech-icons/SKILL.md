---
name: handdraw-tech-icons
description: 检索复用 OpenSketchKit 原生手绘图标并组合可编辑 Excalidraw 画板/素材包，或为缺失组件画简洁的手绘技术 icon（内置参考图、图形词表与提示词编译器）。适用于组件图标检索复用、小样绘制、多图标素材包与图标级架构排布；不用于叙事插画或整张复杂架构图的自由绘制。
---

# 手绘技术图标

目标：让用户尽快拿到风格统一、可编辑的手绘技术图标。优先检索复用 OpenSketchKit 已有的原生图标；库里没有的组件，再将组件语义压缩成小规格，用图像工具按固定画风绘制。默认绘制风格是方形边框、浅色铅笔排线、白色主体和自然黑色复描。用户指定的风格、标签或其他约束优先于这些默认值。

## 先查已有原生图标（复用优先）

当用户要 Excalidraw 原生素材、图标素材包、可编辑架构图里的现成组件图标，或明确要求检索/复用已有图标时，先检索 OpenSketchKit 内置索引（`data/icon-index.json`），不要一上来就生成图片。

从本 skill 所在目录定位脚本（`<skill-directory>` 指本 `SKILL.md` 所在目录）：

```bash
# 1. 搜索（默认输出 JSON，默认隐藏腾讯云 455 库的 mono 黑白重复项）
python3 "<skill-directory>/scripts/search_icons.py" "kubernetes" --limit 5
python3 "<skill-directory>/scripts/search_icons.py" "容器" --collection tencent-pencil-v2 --text

# 2. 多图标组合画板：空格或逗号分隔多个独立图标词，每个词各取最佳匹配，按网格排布成原生 .excalidraw
python3 "<skill-directory>/scripts/search_icons.py" "tke redis mysql" --compose "<task>/output/arch-icons.excalidraw" --cols 3
# 也可以只给筛选条件不给关键词，导出该筛选下的全部图标（不受 --limit 限制）：
python3 "<skill-directory>/scripts/search_icons.py" "" --collection tencent-pencil-v2 --compose "<task>/output/v2-all.excalidraw" --cols 5

# 3. 按精确 ID 导出素材包或自定义排布（ID 来自搜索结果的 id 字段）
python3 "<skill-directory>/scripts/search_icons.py" --ids "pencil-v2-tke,pencil-v2-redis" --export-lib "<task>/output/pack.excalidrawlib"
```

使用规则：

- 先用搜索结果确认匹配项，再决定 `--ids` 精确选择还是直接按关键词 `--compose`/`--export-lib`。关键词拿不准时看返回的 `name`、`title`、`aliases` 和 `style`。
- 画风要分清：腾讯云 455 全量库（`tencent-cloud-all`）是官方轮廓描线排线（蓝/黑白两色）；Pencil V1/V2 是方形边框彩色铅笔排线。同一任务里尽量用 `--collection` 或 `--style` 锁定同一画风；同等匹配度脚本会优先返回更轻量的 V2 图标。
- `--compose` 与 `--export-lib` 输出 JSON 里的 `unmatched` 列出没找到的词。只对真正缺失的组件走下面的生成流程；不要因为一个词没匹配就把整批已有图标也重画一遍。要求全部命中才生成可加 `--strict`。
- 元素来源：本机存在仓库（`OPENSKETCHKIT_HOME` 或脚本自动探测）时直接从本地 `.excalidrawlib` 读取；独立安装的 Skill 会从公开 GitHub raw 地址下载对应 `.excalidrawlib` 到本地缓存（可用 `--cache-dir` 指定；默认缓存 24 小时，用环境变量 `OPENSKETCHKIT_CACHE_TTL` 秒数调整或设 0 每次都向服务器校验，加 `--refresh` 本次强制重拉；条目在缓存中找不到时会自动重拉一次再判断，断网时回退已有有效缓存）。全程只下载公开素材库，**不上传**组件定义、brief 或用户文档；搜索本身完全离线。
- `--compose` 生成的是带分组（每个图标一组 `groupIds`）的网格排布图标底稿，默认把每个图标等比缩放到 `160×160` 外框内以便不同素材集混排（用 `--size` 调整、设 `--size 0` 保持原始尺寸）。用户给出明确拓扑位置时，读取该 `.excalidraw` 后按各图标 `groupIds` 平移整组元素到目标坐标，再补箭头与说明文字；不要逐元素乱挪破坏图标内部结构。
- 诚实交付：只有脚本退出码为 0 且 `out` 文件确实存在时才报告已生成；脚本报错或网络不可达时如实说明并给出本地 `python3 -m http.server` / 仓库路径方案。

## 执行（绘制库中缺失的新图标）

1. 读取组件定义和最新用户纠正。区分功能事实与视觉比喻：文档里的“河流、信件、工匠”不自动意味着要画风景或人物。使用 [规格提取规则](references/brief-prompt.md) 和 [JSON 示例](references/brief.example.json)，写入任务目录的 `data/brief.json`。通常最多三个关键语义、四个主体图形、一个辅助元素；复杂组件先选最有区分度的部分。
2. 保留输入输出方向、审批/隔离条件、同步/异步语义；不知道的关系不要补画。真正影响图义的歧义才询问用户，其余先做小样。
3. 从本 skill 所在目录定位并运行脚本，不依赖当前工作目录或原作者的绝对路径：

   ```bash
   python3 "<skill-directory>/scripts/compile_prompt.py" "<task-directory>/data/brief.json" --out "<task-directory>/data/image-prompt.txt"
   ```

   脚本仅编译提示词，不生成图像。若用户覆盖默认画风，在编译输出中替换对应风格段，保留最终实际使用的提示词；不要让模板覆盖用户意图。
4. 用当前环境可用的图像生成工具实际生成一个小样。附上 [内置参考图](assets/style-reference.png)，明确它只供画风参考。Codex 有内置 `image_gen` 时优先使用；其他 Agent 使用其已配置、支持参考图的绘图工具。不要假设工具名、模型名、密钥或网络能力在每个 Agent 中都相同。没有图片工具时交付提示词与参考图，明确“尚未生成图片”，不冒充成功。
5. 检查生成图：关键语义是否保留、方向是否正确、缩小后是否可辨认、图形是否简洁、是否误复制参考中的服务器/水桶。失败时只修改具体问题并保留已认可部分。通常两轮仍不收敛就回到简化规格；报告局限而不是继续堆否定词。
6. 保存并展示实际产物。文件按 `<task>/assets/`（图片）、`data/`（规格和最终提示词）、`output/`（分享文件）组织。生成图若位于工具默认目录，复制到任务目录。报告实际使用的参考图、图像工具与产物类型。

“画出来”必须有真实工具执行和图片展示；只输出方案或提示词不算完成。用户只要提示词时不调用图片工具。

## 输出模式

- **原生图标检索与组合**：`.excalidraw` 画板或 `.excalidrawlib` 素材包由 `scripts/search_icons.py` 直接输出原生分组元素，可拆组、改色，不经过位图。适合库里已有的产品、AI 助手、设备与游戏图标。
- **PNG 小样**：新图标默认先验证符号和风格；如实说明仍是位图。
- **可编辑 Excalidraw（新图标重绘）**：库里没有的新图标，用户要求原生文件时继续执行 [原生重绘与导入](references/excalidraw.md)，不把 PNG 改扩展名冒充素材库。已有原生图标的小改动优先修改原生元素。
- **多图标（新绘制）**：锁定同一张已认可参考图，逐个替换组件规格。不要为每个图标重新探索画风。

不能保证任意廉价模型、任意图像工具获得相同效果。参考图与模板降低的是文本规划的自由度；实际画面仍取决于绘图工具。不要宣称未经实测的弱模型等效或成本收益。

生成、安装与公开发布是不同操作。仅为公司组件画图不构成公开上传授权；没有用户发布要求时保存在任务目录。
