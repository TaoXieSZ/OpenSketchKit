#!/usr/bin/env python3
"""Build catalog/icons.json and generated preview SVGs for OpenSketchKit.

Stdlib only, Python 3.9+. Output is byte-for-byte deterministic (no timestamps).

Item order: collections in COLLECTION_ORDER; within tencent-cloud-all the
source-catalog.json order with blue then mono per slug; every other collection
sorted by item id.
"""

import html
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPO_URL = "https://github.com/TaoXieSZ/OpenSketchKit"
TENCENT_SOURCE_URL = "https://cloud.tencent.com/act/event/icons"

STYLE_LABELS = {
    "tencent-outline": "腾讯云轮廓排线",
    "pencil-hatch": "彩色铅笔排线",
    "pencil-v2": "铅笔图标 V2（轻量几何）",
    "pencil-brand": "品牌轮廓铅笔手绘",
}

EXTRA_CATEGORIES = [
    ("devices", "设备与硬件"),
    ("games", "游戏"),
    ("ai-tools", "AI 助手与模型"),
    ("software", "软件工具"),
]

# id, label, description, licenseNote, sourceUrl, item sourceNote, tags
COLLECTIONS = [
    {
        "id": "tencent-cloud-all",
        "label": "腾讯云全量手绘图标",
        "description": "455 个腾讯云产品图标，蓝色与黑白两套共 910 项，Excalidraw 原生线条，可拆组编辑。",
        "licenseNote": "腾讯云官方素材的非官方手绘改编；品牌与产品权利归腾讯云及相关权利人，详见 tencent-cloud/README.md。",
        "sourceUrl": TENCENT_SOURCE_URL,
        "itemNote": "腾讯云官方素材非官方手绘改编",
        "tags": ["腾讯云"],
    },
    {
        "id": "tencent-pencil-v1",
        "label": "腾讯云铅笔图标 V1",
        "description": "CVM、CLB、DNS、COS、TKE 五个核心产品的彩色铅笔排线手绘图标。",
        "licenseNote": "非官方铅笔手绘改编，不代表腾讯云官方图标；品牌权利归腾讯云及相关权利人，详见 tencent-cloud/pencil-icons/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/tencent-cloud/pencil-icons",
        "itemNote": "腾讯云产品非官方铅笔手绘改编",
        "tags": ["腾讯云", "铅笔"],
    },
    {
        "id": "tencent-pencil-v2",
        "label": "腾讯云铅笔图标 V2",
        "description": "20 枚轻量几何铅笔图标：重绘 V1 的 CVM、CLB、DNS、COS 并新增 16 枚，独立素材库。",
        "licenseNote": "非官方手绘改编，不代表腾讯云官方图标或品牌规范，详见 tencent-cloud/pencil-icons-v2/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/tencent-cloud/pencil-icons-v2",
        "itemNote": "非官方铅笔手绘改编，不代表腾讯云官方图标",
        "tags": ["腾讯云", "铅笔"],
    },
    {
        "id": "m5stack-switch2",
        "label": "M5Stack 与 Switch 2 设备",
        "description": "12 款 M5Stack 开发板与 Nintendo Switch 2 的铅笔手绘设备图标，共 13 项。",
        "licenseNote": "非官方铅笔手绘改编；M5Stack 与 Nintendo 商标及产品外观权利归各权利人，详见 device-icons/m5stack-switch2/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/device-icons/m5stack-switch2",
        "itemNote": "M5Stack/Nintendo 硬件非官方铅笔手绘改编",
        "tags": ["硬件"],
    },
    {
        "id": "switch-classics",
        "label": "Switch 经典游戏",
        "description": "13 款 Switch 经典游戏的铅笔手绘图标，含中文别名便于检索。",
        "licenseNote": "非官方铅笔手绘改编；游戏名称与角色权利归任天堂及相关发行商，详见 game-icons/switch-classics/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/game-icons/switch-classics",
        "itemNote": "任天堂游戏非官方铅笔手绘改编",
        "tags": ["游戏", "Switch"],
    },
    {
        "id": "ai-assistants",
        "label": "AI 助手与模型",
        "description": "12 个 AI 助手与模型品牌的铅笔手绘图标：ChatGPT、Claude、Kimi、DeepSeek 等。",
        "licenseNote": "非官方手绘改编；轮廓源自 Lobe Icons（MIT），品牌名称与标志权利归各权利人，详见 ai-icons/assistants/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/ai-icons/assistants",
        "itemNote": "非官方手绘改编，品牌权利归各权利人",
        "tags": ["AI"],
    },
    {
        "id": "obs-studio",
        "label": "OBS Studio",
        "description": "OBS Studio 直播录屏软件的品牌铅笔手绘图标。",
        "licenseNote": "非官方铅笔手绘改编；OBS Studio 名称与标志权利归 OBS 项目及相关权利人，详见 software-icons/obs-studio/README.md。",
        "sourceUrl": REPO_URL + "/tree/main/software-icons/obs-studio",
        "itemNote": "OBS Studio 非官方铅笔手绘改编",
        "tags": ["软件"],
    },
]
COLLECTION_BY_ID = {c["id"]: c for c in COLLECTIONS}

# Item order across collections (tencent-cloud-all internally: source order, blue then mono per slug).
COLLECTION_ORDER = [
    "tencent-pencil-v2",
    "tencent-pencil-v1",
    "tencent-cloud-all",
    "m5stack-switch2",
    "switch-classics",
    "ai-assistants",
    "obs-studio",
]

V1_LIBRARY = "tencent-cloud/pencil-icons/output/pencil.excalidrawlib"
V2_LIBRARY = "tencent-cloud/pencil-icons-v2/Tencent-Cloud-Pencil-V2.excalidrawlib"
DEVICE_LIBRARY = "device-icons/m5stack-switch2/output/m5stack-switch2.excalidrawlib"
GAME_LIBRARY = "game-icons/switch-classics/output/switch-classics.excalidrawlib"
AI_LIBRARY = "ai-icons/assistants/output/ai-assistants.excalidrawlib"
OBS_LIBRARY = "software-icons/obs-studio/output/obs-studio.excalidrawlib"

V1_META = {
    "CVM": ("compute-container", ["Cloud Virtual Machine", "云服务器", "腾讯云"]),
    "CLB": ("network-cdn", ["Cloud Load Balancer", "负载均衡", "腾讯云"]),
    "DNS": ("network-cdn", ["Domain Name System", "域名解析", "DNSPod"]),
    "COS": ("storage", ["Cloud Object Storage", "对象存储", "腾讯云"]),
    "TKE": ("compute-container", ["Tencent Kubernetes Engine", "容器服务", "Kubernetes", "K8s", "腾讯云"]),
}

# V2 categories reuse tencent category slugs (README groups: 计算/网络/存储与数据库/消息与监控/权限与安全).
V2_META = {
    "cvm": ("compute-container", ["云服务器"]),
    "tke": ("compute-container", ["容器服务", "Kubernetes"]),
    "scf": ("compute-container", ["云函数", "Serverless"]),
    "tcr": ("compute-container", ["容器镜像服务"]),
    "dns": ("network-cdn", ["域名解析"]),
    "clb": ("network-cdn", ["负载均衡"]),
    "vpc": ("network-cdn", ["私有网络", "专有网络"]),
    "cdn": ("network-cdn", ["内容分发网络"]),
    "cos": ("storage", ["对象存储"]),
    "cbs": ("storage", ["云硬盘", "块存储"]),
    "cfs": ("storage", ["文件存储"]),
    "tdsql": ("database", ["分布式数据库", "MySQL"]),
    "redis": ("database", ["云数据库 Redis"]),
    "ckafka": ("middleware", ["消息队列 Kafka"]),
    "cls": ("devops", ["日志服务"]),
    "tmp": ("devops", ["Prometheus 监控"]),
    "cam": ("security", ["访问管理"]),
    "kms": ("security", ["密钥管理"]),
    "waf": ("security", ["Web 应用防火墙"]),
    "anti-ddos": ("security", ["DDoS 防护", "高防"]),
}

GAME_ALIASES = {
    "fire-emblem-three-houses": ["火焰纹章：风花雪月", "风花雪月", "火焰纹章"],
    "fire-emblem-fortunes-weave": ["火焰之纹章：万缕千丝", "万缕千丝", "火焰纹章"],
    "zelda-botw": ["塞尔达传说：旷野之息", "塞尔达", "旷野之息", "BOTW", "Zelda"],
    "zelda-totk": ["塞尔达传说：王国之泪", "王国之泪", "塞尔达", "TOTK"],
    "mario-odyssey": ["超级马力欧：奥德赛", "马里奥", "马力欧", "奥德赛"],
    "mario-kart-8": ["马力欧卡丁车8 豪华版", "马里奥赛车", "马车8"],
    "smash-ultimate": ["任天堂明星大乱斗 特别版", "大乱斗", "Smash"],
    "animal-crossing": ["集合啦！动物森友会", "动物森友会", "动森"],
    "pokemon-sword-shield": ["宝可梦 剑／盾", "宝可梦", "Pokemon", "精灵宝可梦"],
    "splatoon3": ["斯普拉遁 3", "喷射战士3", "喷喷"],
    "xenoblade3": ["异度神剑 3", "异度之刃3"],
    "metroid-dread": ["密特罗德 生存恐惧", "银河战士", "Metroid"],
    "kirby-forgotten-land": ["星之卡比 探索发现", "卡比", "Kirby"],
}

AI_ALIASES = {
    "chatgpt": ["OpenAI", "GPT", "Chat GPT"],
    "claude": ["Anthropic"],
    "kimi": ["月之暗面", "Moonshot"],
    "deepseek": ["深度求索"],
    "gemini": ["Google Gemini", "谷歌", "Bard"],
    "grok": ["xAI", "马斯克"],
    "copilot": ["Microsoft Copilot", "微软"],
    "meta-ai": ["Meta AI", "Llama", "Meta"],
    "qwen": ["通义千问", "Qwen", "阿里"],
    "doubao": ["豆包", "字节跳动", "ByteDance"],
    "yuanbao": ["腾讯元宝", "元宝"],
    "perplexity": ["Perplexity"],
}

_LIB_CACHE = {}


def load_library(rel):
    """Load a .excalidrawlib once; return {itemId: libraryItem}."""
    if rel not in _LIB_CACHE:
        path = ROOT / rel
        assert path.is_file(), f"library missing: {rel}"
        doc = json.loads(path.read_text(encoding="utf-8"))
        assert doc.get("type") == "excalidrawlib", f"not an excalidrawlib: {rel}"
        items = doc["libraryItems"]
        ids = [it["id"] for it in items]
        assert len(ids) == len(set(ids)), f"duplicate library item ids in {rel}"
        _LIB_CACHE[rel] = {it["id"]: it for it in items}
    return _LIB_CACHE[rel]


def dedup(seq):
    seen = set()
    out = []
    for s in seq:
        s = s.strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def build_search(name, title, aliases, tags, category, category_label, collection, style, variant, item_id, item_id_lib, slug=""):
    parts = [name, title] + list(aliases) + list(tags)
    parts += [category_label, category, collection, style, variant, item_id, item_id_lib]
    if slug:
        parts.append(slug)
    for src in (item_id, item_id_lib, slug):
        if src:
            parts += re.split(r"[^0-9A-Za-z\u4e00-\u9fff]+", src)
    text = " ".join(p for p in parts if p)
    return " ".join(text.lower().split())


def make_item(item_id, name, title, aliases, collection, style, category, variant, tags, preview, library, item_id_lib, category_labels, slug=""):
    coll = COLLECTION_BY_ID[collection]
    assert (ROOT / preview).is_file(), f"preview missing: {preview}"
    lib_items = load_library(library)
    assert item_id_lib in lib_items, f"itemId {item_id_lib} not in {library}"
    aliases = dedup(aliases)
    search = build_search(name, title, aliases, tags, category, category_labels[category], collection, style, variant, item_id, item_id_lib, slug)
    return {
        "id": item_id,
        "name": name,
        "title": title,
        "aliases": aliases,
        "collection": collection,
        "style": style,
        "category": category,
        "variant": variant,
        "tags": list(tags),
        "preview": preview,
        "library": library,
        "itemId": item_id_lib,
        "sourceNote": coll["itemNote"],
        "sourceUrl": coll["sourceUrl"],
        "search": search,
    }


# ---------------------------------------------------------------------------
# Native Excalidraw elements -> SVG (used for the 20 Pencil V2 icons)
# ---------------------------------------------------------------------------

def fmt(v):
    v = round(float(v), 3)
    if v == 0:
        v = 0.0
    s = ("%.3f" % v).rstrip("0").rstrip(".")
    return s if s else "0"


def esc(s):
    return html.escape(str(s), quote=True)


def _stroke_attrs(e):
    attrs = [
        'stroke="%s"' % esc(e.get("strokeColor", "#000000")),
        'stroke-width="%s"' % fmt(e.get("strokeWidth", 2)),
    ]
    opacity = e.get("opacity", 100)
    if opacity != 100:
        attrs.append('opacity="%s"' % fmt(opacity / 100.0))
    stroke_style = e.get("strokeStyle", "solid")
    if stroke_style == "dashed":
        attrs.append('stroke-dasharray="6 4"')
    elif stroke_style == "dotted":
        attrs.append('stroke-dasharray="2 4"')
    return attrs


def _fill(e):
    bg = e.get("backgroundColor")
    return bg if bg and bg != "transparent" else "none"


def elements_to_svg(elements):
    live = [e for e in elements if not e.get("isDeleted")]
    assert live, "no live elements to render"
    min_x = min_y = float("inf")
    max_x = max_y = float("-inf")
    for e in live:
        if e["type"] == "line" and e.get("points"):
            # Points are relative and may be negative; use real geometry, not x/y/width/height.
            for px, py in e["points"]:
                ax, ay = e["x"] + px, e["y"] + py
                min_x, max_x = min(min_x, ax), max(max_x, ax)
                min_y, max_y = min(min_y, ay), max(max_y, ay)
        else:
            min_x, max_x = min(min_x, e["x"]), max(max_x, e["x"] + e["width"])
            min_y, max_y = min(min_y, e["y"]), max(max_y, e["y"] + e["height"])
    pad = 8
    min_x -= pad
    min_y -= pad
    w = max_x - min_x + pad
    h = max_y - min_y + pad
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="%s %s %s %s">'
        % (fmt(min_x), fmt(min_y), fmt(w), fmt(h))
    ]
    for e in live:
        t = e["type"]
        if t == "line":
            pts = " ".join("%s,%s" % (fmt(e["x"] + px), fmt(e["y"] + py)) for px, py in e["points"])
            attrs = _stroke_attrs(e) + ['stroke-linecap="round"', 'stroke-linejoin="round"']
            bg = e.get("backgroundColor")
            if bg and bg != "transparent" and len(e["points"]) >= 3:
                parts.append('<polygon points="%s" fill="%s" %s/>' % (pts, esc(bg), " ".join(attrs)))
            else:
                parts.append('<polyline points="%s" fill="none" %s/>' % (pts, " ".join(attrs)))
        elif t == "rectangle":
            attrs = _stroke_attrs(e) + ['fill="%s"' % esc(_fill(e))]
            if e.get("roundness"):
                attrs.append('rx="4"')
            parts.append(
                '<rect x="%s" y="%s" width="%s" height="%s" %s/>'
                % (fmt(e["x"]), fmt(e["y"]), fmt(e["width"]), fmt(e["height"]), " ".join(attrs))
            )
        elif t == "ellipse":
            attrs = _stroke_attrs(e) + ['fill="%s"' % esc(_fill(e))]
            parts.append(
                '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" %s/>'
                % (
                    fmt(e["x"] + e["width"] / 2), fmt(e["y"] + e["height"] / 2),
                    fmt(e["width"] / 2), fmt(e["height"] / 2), " ".join(attrs),
                )
            )
        elif t == "text":
            fs = e.get("fontSize", 16)
            lh = e.get("lineHeight", 1.25)
            x = fmt(e["x"])
            y0 = e["y"] + fs * 0.8
            attrs = [
                'font-size="%s"' % fmt(fs),
                'fill="%s"' % esc(e.get("strokeColor", "#000000")),
                'stroke="none"',
                'font-family="system-ui, -apple-system, sans-serif"',
            ]
            lines = e.get("text", "").split("\n")
            if len(lines) == 1:
                parts.append('<text x="%s" y="%s" %s>%s</text>' % (x, fmt(y0), " ".join(attrs), esc(lines[0])))
            else:
                spans = ['<tspan x="%s" y="%s">%s</tspan>' % (x, fmt(y0), esc(lines[0]))]
                for ln in lines[1:]:
                    spans.append('<tspan x="%s" dy="%s">%s</tspan>' % (x, fmt(fs * lh), esc(ln)))
                parts.append("<text %s>%s</text>" % (" ".join(attrs), "".join(spans)))
        else:
            raise AssertionError(f"unsupported element type: {t}")
    parts.append("</svg>")
    svg = "\n".join(parts) + "\n"
    ET.fromstring(svg)
    return svg


# ---------------------------------------------------------------------------
# Collection builders
# ---------------------------------------------------------------------------

def build_tencent_all(source_catalog, category_labels):
    items = []
    for entry in source_catalog:
        slug = entry["slug"]
        cat = entry["category_slug"]
        blue_preview = f"tencent-cloud/assets/all/{slug}.svg"
        mono_preview = f"catalog/previews/mono/{slug}.svg"
        for variant in ("blue", "mono"):
            library = f"tencent-cloud/output/all/libraries/{cat}-{variant}.excalidrawlib"
            item_id_lib = f"tc-{slug}-{variant}"
            lib_item = load_library(library)[item_id_lib]
            title = (lib_item.get("name") or "").strip() or entry["name"]
            preview = blue_preview if variant == "blue" else mono_preview
            items.append(make_item(
                f"tc-all:{slug}:{variant}", entry["name"], title, entry.get("aliases", []),
                "tencent-cloud-all", "tencent-outline", cat, variant,
                COLLECTION_BY_ID["tencent-cloud-all"]["tags"], preview, library, item_id_lib,
                category_labels, slug=slug,
            ))
    return items


def build_pencil_v1(category_labels):
    items = []
    for lib_item in sorted(load_library(V1_LIBRARY).values(), key=lambda it: it["id"]):
        code = lib_item["name"].split(" · ")[0]
        category, aliases = V1_META[code]
        items.append(make_item(
            f"pencil-v1:{code.lower()}", code, lib_item["name"], aliases,
            "tencent-pencil-v1", "pencil-hatch", category, "default",
            COLLECTION_BY_ID["tencent-pencil-v1"]["tags"],
            f"tencent-cloud/pencil-icons/assets/{code}.svg", V1_LIBRARY, lib_item["id"],
            category_labels, slug=code.lower(),
        ))
    return items


def build_pencil_v2(category_labels):
    items = []
    out_dir = ROOT / "catalog/previews/pencil-v2"
    for lib_item in sorted(load_library(V2_LIBRARY).values(), key=lambda it: it["id"]):
        slug = lib_item["id"][len("pencil-v2-"):]
        name, _, expansion = lib_item["name"].partition(" — ")
        category, zh_aliases = V2_META[slug]
        aliases = ([expansion] if expansion else []) + zh_aliases
        svg = elements_to_svg(lib_item["elements"])
        (out_dir / f"{slug}.svg").write_text(svg, encoding="utf-8")
        items.append(make_item(
            lib_item["id"], name, lib_item["name"], aliases,
            "tencent-pencil-v2", "pencil-v2", category, "default",
            COLLECTION_BY_ID["tencent-pencil-v2"]["tags"],
            f"catalog/previews/pencil-v2/{slug}.svg", V2_LIBRARY, lib_item["id"],
            category_labels, slug=slug,
        ))
    return items


def build_devices(category_labels):
    items = []
    for lib_item in sorted(load_library(DEVICE_LIBRARY).values(), key=lambda it: it["id"]):
        stem = lib_item["id"][len("device-"):]
        name = lib_item["name"].replace(" · Pencil", "")
        if stem == "switch2":
            aliases = ["Switch 2", "Nintendo Switch 2", "任天堂", "游戏机"]
        else:
            aliases = [stem.replace("-", " "), "M5Stack", "开发板", "单片机", "ESP32"]
        items.append(make_item(
            lib_item["id"], name, lib_item["name"], aliases,
            "m5stack-switch2", "pencil-hatch", "devices", "default",
            COLLECTION_BY_ID["m5stack-switch2"]["tags"],
            f"device-icons/m5stack-switch2/assets/{stem}.svg", DEVICE_LIBRARY, lib_item["id"],
            category_labels, slug=stem,
        ))
    return items


def build_games(category_labels):
    items = []
    for lib_item in sorted(load_library(GAME_LIBRARY).values(), key=lambda it: it["id"]):
        stem = lib_item["id"][len("game-"):]
        name = lib_item["name"].replace(" · Pencil", "")
        aliases = GAME_ALIASES[stem] + ["Switch"]
        items.append(make_item(
            lib_item["id"], name, lib_item["name"], aliases,
            "switch-classics", "pencil-hatch", "games", "default",
            COLLECTION_BY_ID["switch-classics"]["tags"],
            f"game-icons/switch-classics/assets/{stem}.svg", GAME_LIBRARY, lib_item["id"],
            category_labels, slug=stem,
        ))
    return items


def build_ai(category_labels):
    items = []
    for lib_item in sorted(load_library(AI_LIBRARY).values(), key=lambda it: it["id"]):
        stem = lib_item["id"][len("ai-"):]
        name = lib_item["name"].replace(" · Pencil", "")
        items.append(make_item(
            lib_item["id"], name, lib_item["name"], AI_ALIASES[stem],
            "ai-assistants", "pencil-brand", "ai-tools", "default",
            COLLECTION_BY_ID["ai-assistants"]["tags"],
            f"ai-icons/assistants/assets/{stem}.svg", AI_LIBRARY, lib_item["id"],
            category_labels, slug=stem,
        ))
    return items


def build_obs(category_labels):
    lib_item = load_library(OBS_LIBRARY)["software-obs-studio"]
    return [make_item(
        "software-obs-studio", "OBS Studio", lib_item["name"],
        ["OBS", "Open Broadcaster Software", "直播", "录屏", "推流"],
        "obs-studio", "pencil-brand", "software", "default",
        COLLECTION_BY_ID["obs-studio"]["tags"],
        "software-icons/obs-studio/assets/obs-studio.svg", OBS_LIBRARY, "software-obs-studio",
        category_labels, slug="obs-studio",
    )]


def generate_mono_previews(source_catalog):
    out_dir = ROOT / "catalog/previews/mono"
    for entry in source_catalog:
        slug = entry["slug"]
        src = ROOT / f"tencent-cloud/assets/all/{slug}.svg"
        text = src.read_text(encoding="utf-8")
        text = re.sub(r"#0052d9", "#343a40", text, flags=re.IGNORECASE)
        text = re.sub(r"#6c9dde", "#8b929a", text, flags=re.IGNORECASE)
        (out_dir / f"{slug}.svg").write_text(text, encoding="utf-8")


def main():
    source_catalog = json.loads((ROOT / "tencent-cloud/data/source-catalog.json").read_text(encoding="utf-8"))
    assert len(source_catalog) == 455, f"expected 455 tencent slugs, got {len(source_catalog)}"

    categories = []
    category_labels = {}
    for entry in source_catalog:
        cid = entry["category_slug"]
        if cid not in category_labels:
            category_labels[cid] = entry["category"]
            categories.append({"id": cid, "label": entry["category"]})
    for cid, label in EXTRA_CATEGORIES:
        category_labels[cid] = label
        categories.append({"id": cid, "label": label})

    previews_root = ROOT / "catalog/previews"
    for sub in ("mono", "pencil-v2"):
        p = previews_root / sub
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)

    generate_mono_previews(source_catalog)

    builders = {
        "tencent-cloud-all": lambda: build_tencent_all(source_catalog, category_labels),
        "tencent-pencil-v1": lambda: build_pencil_v1(category_labels),
        "tencent-pencil-v2": lambda: build_pencil_v2(category_labels),
        "m5stack-switch2": lambda: build_devices(category_labels),
        "switch-classics": lambda: build_games(category_labels),
        "ai-assistants": lambda: build_ai(category_labels),
        "obs-studio": lambda: build_obs(category_labels),
    }
    items = []
    for cid in COLLECTION_ORDER:
        items.extend(builders[cid]())

    assert len(items) == 974, f"expected 974 items, got {len(items)}"
    ids = [i["id"] for i in items]
    assert len(set(ids)) == 974, "duplicate item ids"
    assert all(re.fullmatch(r"[A-Za-z0-9:_-]+", i) for i in ids), "non URL-safe id"
    used_categories = {i["category"] for i in items}
    assert used_categories <= set(category_labels), "item references unknown category"

    styles = [{"id": sid, "label": STYLE_LABELS[sid]} for sid in sorted(STYLE_LABELS)]
    collections = [
        {k: c[k] for k in ("id", "label", "description", "licenseNote", "sourceUrl")}
        for c in COLLECTIONS
    ]
    catalog = {
        "schemaVersion": 1,
        "name": "OpenSketchKit Icon Catalog",
        "repository": REPO_URL,
        "generatedBy": "scripts/build_catalog.py",
        "counts": {
            "items": len(items),
            "collections": len(collections),
            "styles": len(styles),
            "categories": len(categories),
        },
        "styles": styles,
        "collections": collections,
        "categories": categories,
        "items": items,
    }

    out = ROOT / "catalog/icons.json"
    payload = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
    out.write_text(payload, encoding="utf-8")
    compact = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    per_collection = {}
    for i in items:
        per_collection[i["collection"]] = per_collection.get(i["collection"], 0) + 1
    print(json.dumps({
        "items": len(items),
        "collections": len(collections),
        "styles": len(styles),
        "categories": len(categories),
        "perCollection": per_collection,
        "bytes": len(payload.encode("utf-8")),
        "compactBytes": len(compact.encode("utf-8")),
        "monoPreviews": len(list((previews_root / "mono").glob("*.svg"))),
        "pencilV2Previews": len(list((previews_root / "pencil-v2").glob("*.svg"))),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()