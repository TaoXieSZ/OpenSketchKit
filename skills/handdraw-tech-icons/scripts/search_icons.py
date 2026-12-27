"""Search OpenSketchKit native icons and compose/export them without a browser (stdlib only)."""
import argparse
import json
import math
from pathlib import Path
import sys

import icon_store


COLLECTION_TIEBREAK = {
    'tencent-pencil-v2': 0,
    'tencent-pencil-v1': 1,
    'ai-assistants': 2,
    'tencent-cloud-all': 3,
    'm5stack-switch2': 4,
    'obs-studio': 5,
    'switch-classics': 6,
}

SUMMARY_KEYS = (
    'id', 'name', 'title', 'aliases', 'collection', 'style', 'category',
    'variant', 'preview', 'library', 'itemId', 'sourceNote',
)


def entry_summary(entry, score=None):
    out = {k: entry[k] for k in SUMMARY_KEYS if k in entry}
    if score is not None:
        out['score'] = score
    return out


def _score_one(entry, q):
    name = entry.get('name', '').lower()
    title = entry.get('title', '').lower()
    aliases = [a.lower() for a in entry.get('aliases', [])]
    hay = entry.get('search', '')
    tokens = q.split()
    if q and not all(t in hay for t in tokens):
        return None
    if not q:
        score = 50
    elif q == name or q == entry.get('id', '').lower():
        score = 100
    elif q in aliases:
        score = 92
    elif name.startswith(q):
        score = 84
    elif q in name:
        score = 76
    elif q in title:
        score = 70
    elif any(a.startswith(q) for a in aliases):
        score = 62
    else:
        score = 40
    return score


def search_items(index, query='', collection='', style='', category='', variant='',
                 all_variants=False):
    q = ' '.join(query.strip().lower().split())
    candidates = []
    for entry in index['items']:
        if collection and entry.get('collection') != collection:
            continue
        if style and entry.get('style') != style:
            continue
        if category and entry.get('category') != category:
            continue
        if variant and entry.get('variant') != variant:
            continue
        if not all_variants and not variant and entry.get('variant') == 'mono':
            continue
        score = _score_one(entry, q)
        if score is None:
            continue
        candidates.append((score, entry))
    candidates.sort(key=lambda pair: (
        -pair[0],
        COLLECTION_TIEBREAK.get(pair[1].get('collection'), 99),
        len(pair[1].get('name', '')),
        pair[1].get('id', ''),
    ))
    ranked = [(entry, score) for score, entry in candidates]
    return ranked, len(ranked)


def split_terms(query):
    if any(sep in query for sep in (',', '，', '、')):
        for ch in ('，', '、'):
            query = query.replace(ch, ',')
        return [t.strip() for t in query.split(',') if t.strip()]
    return [t for t in query.strip().split() if t]


def resolve_entries(args, index):
    filters = dict(
        collection=args.collection, style=args.style, category=args.category,
        variant=args.variant, all_variants=args.all_variants,
    )
    by_id = {it['id']: it for it in index['items']}
    unmatched = []
    if args.ids:
        wanted = [x.strip() for x in args.ids.split(',') if x.strip()]
        entries = []
        for wid in wanted:
            if wid in by_id:
                entries.append(by_id[wid])
            else:
                unmatched.append(wid)
        return entries, unmatched

    if args.compose or args.export_lib or args.each:
        terms = split_terms(args.query) if args.query.strip() else []
        if not terms and (args.collection or args.style or args.category or args.variant):
            ranked, _ = search_items(index, '', **filters)
            return [e for e, _ in ranked], []
        if terms:
            chosen = []
            for term in terms:
                ranked, _ = search_items(index, term, **filters)
                if ranked:
                    chosen.append(ranked[0][0])
                else:
                    unmatched.append(term)
            return chosen, unmatched
        if args.compose or args.export_lib:
            return [], []

    ranked, _ = search_items(index, args.query, **filters)
    return [e for e, _ in ranked[:max(1, args.limit)]], []


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='检索 OpenSketchKit 已有原生手绘图标，并可导出 .excalidraw 画板或 .excalidrawlib 素材库。'
    )
    parser.add_argument('query', nargs='?', default='', help='搜索词；配合 --compose/--export-lib 时用空格或逗号分隔多个图标')
    parser.add_argument('--limit', type=int, default=10, help='搜索模式最多返回条数（默认 10；不影响按 --collection 等条件整组导出）')
    parser.add_argument('--collection', default='', help='按素材集 ID 过滤')
    parser.add_argument('--style', default='', help='按画风 ID 过滤')
    parser.add_argument('--category', default='', help='按分类 ID 过滤')
    parser.add_argument('--variant', choices=['blue', 'mono', 'default'], default='', help='按配色过滤')
    parser.add_argument('--all-variants', action='store_true', help='默认已隐藏腾讯云 455 库的 mono 重复项，加此参数全部显示')
    parser.add_argument('--each', action='store_true', help='把查询拆成多个独立图标词分别取最佳匹配')
    parser.add_argument('--ids', default='', help='按逗号分隔的精确 item id 列表选择（保持顺序，允许重复）')
    parser.add_argument('--compose', default='', metavar='OUT.excalidraw', help='将选中图标按网格排布导出为原生 .excalidraw 文件')
    parser.add_argument('--export-lib', default='', metavar='OUT.excalidrawlib', help='将选中图标导出为单个 .excalidrawlib 素材库')
    parser.add_argument('--cols', type=int, default=0, help='--compose 网格列数（默认按数量取平方根附近）')
    parser.add_argument('--size', type=float, default=160.0, help='--compose 每个图标等比缩放到目标外框边长（默认 160，设 0 保持原始尺寸）')
    parser.add_argument('--cell-width', type=int, default=0, help='--compose 每格宽度（默认 size+120）')
    parser.add_argument('--cell-height', type=int, default=0, help='--compose 每格高度（默认 size+140）')
    parser.add_argument('--no-labels', action='store_true', help='--compose 时去掉图标自带文字标签')
    parser.add_argument('--strict', action='store_true', help='有任一查询词未匹配时不写文件并以退出码 2 结束')
    parser.add_argument('--repo-root', default=None, help='本地 OpenSketchKit 仓库根目录（也可用环境变量 OPENSKETCHKIT_HOME）')
    parser.add_argument('--cache-dir', default=None, help='远程素材库缓存目录（仅在本地仓库不可用时使用）')
    parser.add_argument('--refresh', action='store_true', help='强制重新拉取远程素材库，跳过本地磁盘缓存（可用 OPENSKETCHKIT_CACHE_TTL 秒数调整默认 24 小时 TTL）')
    parser.add_argument('--index', default=None, help='自定义图标索引 JSON 路径')
    parser.add_argument('--text', action='store_true', help='以纯文本而非 JSON 输出搜索结果')
    args = parser.parse_args(argv)
    if not math.isfinite(args.size) or args.size < 0:
        parser.error('--size 必须是有限的非负数（0 表示保持原始尺寸）')

    try:
        index = icon_store.load_index(args.index, args.repo_root)
    except Exception as exc:
        print(f'加载索引失败：{exc}', file=sys.stderr)
        return 1

    is_action = bool(args.compose or args.export_lib)
    entries, unmatched = resolve_entries(args, index)

    if unmatched and args.strict:
        print(json.dumps({'status': 'unmatched', 'unmatched': unmatched}, ensure_ascii=False, indent=2))
        return 2

    if is_action:
        if not entries:
            print(json.dumps({
                'status': 'error',
                'message': '没有匹配到任何图标，未生成文件。请提供关键词（空格或逗号分隔多个图标）或 --collection/--style 筛选；先用不带 --compose/--export-lib 的搜索确认关键词。',
                'unmatched': unmatched,
            }, ensure_ascii=False, indent=2))
            return 1
        lib_cache = {}
        loaded = []
        try:
            for entry in entries:
                it = icon_store.get_library_item(
                    entry, repo_root=args.repo_root, cache_dir=args.cache_dir,
                    lib_cache=lib_cache, force_refresh=args.refresh,
                )
                loaded.append((entry, it))
        except Exception as exc:
            print(f'读取素材元素失败：{exc}', file=sys.stderr)
            return 1

        outputs = {}
        if args.compose:
            groups = [
                icon_store.normalize_group(
                    icon_store.clone_elements(it['elements'], include_label=not args.no_labels),
                    args.size,
                )
                for _, it in loaded
            ]
            cols = args.cols if args.cols > 0 else max(1, math.ceil(math.sqrt(len(groups))))
            cw = args.cell_width if args.cell_width > 0 else int(args.size + 120) if args.size > 0 else 280
            ch = args.cell_height if args.cell_height > 0 else int(args.size + 140) if args.size > 0 else 300
            flat = icon_store.layout_grid(
                groups, cols=cols, cell_width=cw, cell_height=ch
            )
            out_path = icon_store.write_json(args.compose, icon_store.make_scene(flat))
            outputs['compose'] = {
                'out': str(out_path.resolve()),
                'cols': cols,
                'totalElements': len(flat),
                'items': [
                    {'id': e['id'], 'name': e['name']} for e in entries
                ],
            }
        if args.export_lib:
            specs = [
                {'name': it.get('name') or entry['title'], 'elements': it['elements']}
                for entry, it in loaded
            ]
            lib = icon_store.make_library(specs)
            out_path = icon_store.write_json(args.export_lib, lib)
            outputs['library'] = {
                'out': str(out_path.resolve()),
                'items': len(lib['libraryItems']),
            }

        print(json.dumps({
            'status': 'ok',
            'matched': len(entries),
            'unmatched': unmatched,
            **outputs,
        }, ensure_ascii=False, indent=2))
        return 0

    if args.text:
        for entry in entries:
            aliases = ' / '.join(entry.get('aliases', [])[:4])
            print(f"{entry['id']}  {entry['name']}  [{entry['collection']} · {entry['variant']}]  {aliases}")
        return 0

    print(json.dumps({
        'query': args.query,
        'returned': len(entries),
        'unmatched': unmatched,
        'results': [entry_summary(e) for e in entries],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
