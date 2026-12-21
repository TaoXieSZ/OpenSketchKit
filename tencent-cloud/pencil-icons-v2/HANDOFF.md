# 腾讯云铅笔图标 V2 · Orca 交接

## 已完成

- V2 独立放在 `tencent-cloud/pencil-icons-v2/`。20 枚图标均为 Excalidraw 原生元素；每枚图标单独成组，不含嵌入图片。V1 与 455 款旧库不变。
- [总览画板](./Tencent-Cloud-Pencil-V2.excalidraw)是编辑入口，[素材库](./Tencent-Cloud-Pencil-V2.excalidrawlib)是复用入口，[PNG](./Tencent-Cloud-Pencil-V2-preview.png)只作预览。此 PR 不包含生成脚本，也不发布到 Marketplace。
- 设计上用五种颜色区分类别，排线集中在左下，主体留白。缩小后优先靠轮廓辨认，例如 COS 是桶、CBS 是块、CFS 是文件夹。新增图标沿用对应类别颜色，不使用官方产品 Logo。

## 验证到哪一步

已检查两个 JSON 的导出类型、版本、元素 ID、分组、标签、坐标及原生元素类型。素材库含 20 项、274 个原生元素。已核对 PNG 预览和原交付文件。尚未在 Excalidraw 界面实测导入、拆组、改色和重导出。

## 在 Orca 接手

1. 基于本 PR 的 `assets/tencent-cloud-pencil-v2` 分支创建 worktree。先打开总览画板，再把素材库导入一个空白 Excalidraw 文件，验收栏里有 20 项。
2. 把 COS、CBS、CFS 与 CLB、CVM 拖到同一张图，缩到 50% 检查辨识度。试一次拆组、改色和保存后重开，确认轮廓与排线仍可编辑。
3. 如果需要改图形，在总览画板修改后同步导出素材库及 PNG。保持图标名称、数量、单图分组和文档一致。只在 V2 目录改动，不覆盖 V1。通过导入后再决定是否扩充产品或单独投稿 Marketplace。
