# Nintendo Switch / Switch 2 游戏手绘图标

12 款经典 NS 游戏，加上 Switch 2 的《火焰之纹章 万缕千丝》，共 **13 枚简化象征物图标**。沿用项目的铅笔风格：160 × 160 方形边框、浅色交叉排线、白色主体和自然黑色复描；主体采用不同倾角与轻微俯视，外框和标签保持水平。每枚图标独立分组，所有轮廓、细节和标签都可编辑。

![13 款 NS / Switch 2 游戏图标](./assets/icon-sheet.png)

## 下载

- **[Excalidraw 素材库](./output/switch-classics.excalidrawlib)**：13 个独立英文条目。
- [可编辑总览画布](./output/icon-sheet.excalidraw) · [浏览与单个下载页](./output/index.html)
- [PNG 总览](./assets/icon-sheet.png) · [小图检查](./assets/icon-sheet-small.png) · [真实 Excalidraw 渲染](./assets/native-sheet.png)
- `assets/` 包含每枚图标的 SVG 和 512 px PNG；`output/` 包含对应的单图标 `.excalidraw`。

## 图标与象征物

| 游戏 | 标签 | 画面 |
|---|---|---|
| 火焰纹章：风花雪月 | FE THREE HOUSES | 纹章盾牌、斜剑和三颗菱形 |
| 火焰之纹章：万缕千丝 | FE FORTUNES WEAVE | 中央织针、四条交织线和四个线结 |
| 塞尔达传说：旷野之息 | ZELDA BOTW | 插入基座的大师剑 |
| 塞尔达传说：王国之泪 | ZELDA TOTK | 悬浮岛、螺旋纹记和浮石 |
| 超级马里奥：奥德赛 | MARIO ODYSSEY | 带双眼的帽子 |
| 马里奥赛车 8 豪华版 | MARIO KART 8 | 卡丁车和方格旗 |
| 任天堂明星大乱斗特别版 | SMASH ULTIMATE | 圆形与错位十字纹记 |
| 集合啦！动物森友会 | ANIMAL CROSSING | 带缺口与叶脉的叶子 |
| 宝可梦剑／盾 | POKEMON S/S | 精灵球、剑与盾 |
| 斯普拉遁 3 | SPLATOON 3 | 鱿鱼和墨滴 |
| 异度神剑 3 | XENOBLADE 3 | 带圆环的未来长剑 |
| 密特罗德：生存恐惧 | METROID DREAD | 装甲头盔与宽面罩 |
| 星之卡比：探索发现 | KIRBY | 圆球轮廓、眼睛和大脚 |

这些是可缩小的象征物，不是游戏封面或人物插画的复刻。标签采用短英文名称，素材库条目保留完整英文游戏名。《万缕千丝》依据 [任天堂官方页面](https://www.nintendo.com/us/store/products/fire-emblem-fortunes-weave-switch-2/) 的四位主角与交错旅程主题绘制，不复刻封面。

## 制作与来源

- 固定画风参考：`skills/handdraw-tech-icons/assets/style-reference.png`。
- 游戏名称依据任天堂官方页面，逐款 URL 见 `data/sources.json`。
- `data/briefs/` 保存精简规格；`data/image-prompts/` 是固定编译器生成的提示词归档。
- 实际画面由 `scripts/build.py` 和 `scripts/pencil.py` 以确定性原生几何绘制，PNG 由 `rsvg-convert` 导出；没有调用生成式图像模型。
- 非官方手绘改编，游戏名称、角色和原设计权利归相应权利人；未自动提交 Excalidraw 官方公共图库。

## 重建与验证

从仓库根目录执行：

```bash
for brief in game-icons/switch-classics/data/briefs/*.json; do
  slug="$(basename "$brief" .json)"
  python3 skills/handdraw-tech-icons/scripts/compile_prompt.py \
    "$brief" --out "game-icons/switch-classics/data/image-prompts/$slug.txt"
done
python3 game-icons/switch-classics/scripts/build.py
node game-icons/switch-classics/scripts/render.cjs
```

构建使用 Python 标准库；PNG 导出需要本机 `rsvg-convert`。真实编辑器检查需要已有 Codex Playwright 运行时和 Google Chrome。

已验证：13 个素材条目、2,398 个原生 line/text 元素，无嵌入图片；ID 唯一、坐标有限、尺寸非负、分组完整。小图已逐项目视检查，真实 Excalidraw 加载后仍为 2,398 个元素，原生选择正常。

限制：`.excalidrawlib` 的系统文件选择器导入与批量放置性能未实测；编辑器验证使用场景加载。记录见 `data/validation.json` 和 `data/browser-validation.json`。
