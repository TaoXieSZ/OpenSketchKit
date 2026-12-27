"""Load OpenSketchKit library items and build native Excalidraw scenes/libraries (stdlib only)."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import random
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

REPO_OWNER_NAME = 'TaoXieSZ/OpenSketchKit'
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'


def nanoid(size=20, rng=None):
    chooser = rng if rng is not None else random.SystemRandom()
    return ''.join(chooser.choices(ALPHABET, k=size))


def find_repo_root(explicit=None):
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env_root = os.environ.get('OPENSKETCHKIT_HOME')
    if env_root:
        candidates.append(Path(env_root))
    candidates.append(Path(__file__).resolve().parents[3])
    cwd = Path.cwd().resolve()
    candidates.extend([cwd, *cwd.parents])
    seen = set()
    for c in candidates:
        try:
            r = c.expanduser().resolve()
        except OSError:
            continue
        if r in seen:
            continue
        seen.add(r)
        if (r / 'catalog/icons.json').is_file() or (r / 'tencent-cloud/data/source-catalog.json').is_file():
            return r
    return None


def default_index_path(repo_root=None):
    root = find_repo_root(repo_root)
    if root is not None and (root / 'catalog/icons.json').is_file():
        return root / 'catalog/icons.json'
    bundled = Path(__file__).resolve().parents[1] / 'data' / 'icon-index.json'
    if bundled.is_file():
        return bundled
    raise FileNotFoundError(
        '未找到图标索引 icon-index.json / catalog/icons.json。'
        '若在仓库内，请先运行 python3 scripts/build_catalog.py；也可通过 --index 指定路径。'
    )


def load_index(path=None, repo_root=None):
    p = Path(path).expanduser() if path else default_index_path(repo_root)
    data = json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data.get('items'), list):
        raise ValueError(f'索引格式不正确（缺少 items 列表）：{p}')
    return data


def _validate_rel_path(rel, suffix):
    text = str(rel or '')
    pure = PurePosixPath(text)
    if (not text or pure.is_absolute() or '..' in pure.parts or '\\' in text
            or ':' in text or not text.endswith(suffix)):
        raise ValueError(f'不安全的相对路径：{rel!r}')


def _parse_library(raw, origin):
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get('type') != 'excalidrawlib' or not isinstance(data.get('libraryItems'), list):
        raise ValueError(f'不是有效的 Excalidraw 素材库文件：{origin}')
    return data


def _atomic_write_bytes(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(payload)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_library(lib_rel, repo_root=None, cache_dir=None, ref=None, timeout=30, force_refresh=False):
    _validate_rel_path(lib_rel, '.excalidrawlib')
    root = find_repo_root(repo_root)
    if root is not None:
        local = root / lib_rel
        if local.is_file():
            return _parse_library(local.read_bytes(), str(local)), str(local)

    ref_name = ref or os.environ.get('OPENSKETCHKIT_REF', 'main')
    quoted_ref = urllib.parse.quote(ref_name, safe='')
    quoted_rel = urllib.parse.quote(lib_rel, safe='/')
    url = f'https://raw.githubusercontent.com/{REPO_OWNER_NAME}/{quoted_ref}/{quoted_rel}'

    raw_cache = cache_dir or os.environ.get('OPENSKETCHKIT_CACHE', '')
    if raw_cache:
        base_cache = Path(raw_cache).expanduser()
    else:
        try:
            base_cache = Path.home() / '.cache' / 'opensketchkit'
            base_cache.mkdir(parents=True, exist_ok=True)
        except OSError:
            base_cache = Path(tempfile.mkdtemp(prefix='opensketchkit-cache-'))
    safe_ref_prefix = re.sub(r'[^A-Za-z0-9._-]', '_', ref_name)[:32]
    ref_dir = f"{safe_ref_prefix}-{hashlib.sha256(ref_name.encode('utf-8')).hexdigest()[:12]}"
    cache_path = base_cache / ref_dir / Path(lib_rel)
    meta_path = cache_path.with_name(cache_path.name + '.meta.json')

    cached_data = None
    cached_etag = None
    if cache_path.is_file():
        try:
            cached_raw = cache_path.read_bytes()
            parsed = _parse_library(cached_raw, str(cache_path))
            meta = {}
            if meta_path.is_file():
                try:
                    meta = json.loads(meta_path.read_text(encoding='utf-8'))
                except (ValueError, OSError):
                    meta = {}
            if isinstance(meta, dict) and meta.get('sha256'):
                if meta['sha256'] != hashlib.sha256(cached_raw).hexdigest():
                    raise ValueError('cache content does not match stored meta digest')
                cached_etag = meta.get('etag') or None
            cached_data = parsed
        except (ValueError, OSError):
            cached_data = None
            cached_etag = None

    try:
        ttl = float(os.environ.get('OPENSKETCHKIT_CACHE_TTL', '86400'))
    except ValueError:
        ttl = 86400.0
    if cached_data is not None and not force_refresh and ttl > 0:
        try:
            age = max(0.0, time.time() - cache_path.stat().st_mtime)
        except OSError:
            age = float('inf')
        if age < ttl:
            return cached_data, str(cache_path)

    headers = {'User-Agent': 'OpenSketchKit-handdraw-tech-icons'}
    if cached_data is not None and not force_refresh and cached_etag:
        headers['If-None-Match'] = cached_etag
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            etag = resp.headers.get('ETag') if getattr(resp, 'headers', None) is not None else None
        data = _parse_library(raw, url)
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and cached_data is not None and not force_refresh:
            try:
                os.utime(cache_path, None)
            except OSError:
                pass
            return cached_data, str(cache_path)
        if exc.code != 304 and cached_data is not None:
            return cached_data, str(cache_path)
        raise RuntimeError(
            f'本地仓库未找到素材库 {lib_rel}，从 GitHub 下载失败（HTTP {exc.code}）。'
            '可设置 OPENSKETCHKIT_HOME=/path/to/OpenSketchKit 指向本地克隆。'
        ) from exc
    except Exception as exc:
        if cached_data is not None:
            return cached_data, str(cache_path)
        raise RuntimeError(
            f'本地仓库未找到素材库 {lib_rel}，从 GitHub 下载也失败：{exc}。'
            '可设置 OPENSKETCHKIT_HOME=/path/to/OpenSketchKit 指向本地克隆。'
        ) from exc

    try:
        meta_raw = json.dumps({
            'etag': etag or '',
            'sha256': hashlib.sha256(raw).hexdigest(),
        }).encode('utf-8')
        _atomic_write_bytes(cache_path, raw)
        _atomic_write_bytes(meta_path, meta_raw)
    except OSError:
        pass
    return data, url


def _find_matching_item(items, entry):
    for it in items:
        if isinstance(it, dict) and it.get('id') == entry['itemId']:
            return it
    for it in items:
        if isinstance(it, dict) and it.get('name') == entry.get('title'):
            return it
    return None


def get_library_item(entry, repo_root=None, cache_dir=None, lib_cache=None, force_refresh=False):
    lib_rel = entry['library']
    if lib_cache is not None and lib_rel in lib_cache:
        lib_data = lib_cache[lib_rel]
    else:
        lib_data, _ = load_library(
            lib_rel, repo_root=repo_root, cache_dir=cache_dir, force_refresh=force_refresh
        )
        if lib_cache is not None:
            lib_cache[lib_rel] = lib_data
    found = _find_matching_item(lib_data['libraryItems'], entry)
    if found is None:
        fresh_lib, _ = load_library(
            lib_rel, repo_root=repo_root, cache_dir=cache_dir, force_refresh=True
        )
        found = _find_matching_item(fresh_lib['libraryItems'], entry)
        if found is not None and lib_cache is not None:
            lib_cache[lib_rel] = fresh_lib
    if found is not None:
        return found
    raise KeyError(f"素材库 {lib_rel} 中找不到条目 {entry.get('itemId')} ({entry.get('title')})")


def elements_bbox(elements):
    boxes = []
    for e in elements:
        if e.get('isDeleted'):
            continue
        pts = e.get('points') if e.get('type') in ('line', 'arrow', 'freedraw') else None
        if pts:
            xs = [e['x'] + p[0] for p in pts]
            ys = [e['y'] + p[1] for p in pts]
            boxes.append((min(xs), min(ys), max(xs), max(ys)))
        else:
            boxes.append((e['x'], e['y'], e['x'] + e.get('width', 0), e['y'] + e.get('height', 0)))
    if not boxes:
        return (0.0, 0.0, 0.0, 0.0)
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def clone_elements(elements, include_label=True, rng=None, used_ids=None):
    chooser = rng if rng is not None else random.SystemRandom()
    used = set() if used_ids is None else used_ids
    filtered = [
        e for e in elements
        if not e.get('isDeleted') and (include_label or e.get('type') != 'text')
    ]
    if not filtered:
        raise ValueError('元素列表为空（或全部是被过滤的文字元素）')

    def fresh_id():
        while True:
            v = nanoid(20, chooser)
            if v not in used:
                used.add(v)
                return v

    id_map = {}
    group_map = {}
    cloned = copy.deepcopy(filtered)
    for e in cloned:
        old_id = e['id']
        e['id'] = fresh_id()
        id_map[old_id] = e['id']
    for e in cloned:
        old_groups = e.get('groupIds') or []
        new_groups = []
        for g in old_groups:
            if g not in group_map:
                group_map[g] = 'group-' + nanoid(16, chooser)
            new_groups.append(group_map[g])
        e['groupIds'] = new_groups
        if 'frameId' in e and e['frameId'] is not None:
            e['frameId'] = id_map.get(e['frameId'])
        if isinstance(e.get('boundElements'), list):
            mapped = []
            for b in e['boundElements']:
                if isinstance(b, dict) and b.get('id') in id_map:
                    nb = dict(b)
                    nb['id'] = id_map[b['id']]
                    mapped.append(nb)
                elif isinstance(b, str) and b in id_map:
                    mapped.append(id_map[b])
            e['boundElements'] = mapped
        if e.get('containerId'):
            e['containerId'] = id_map.get(e['containerId'])
        for key in ('startBinding', 'endBinding'):
            if isinstance(e.get(key), dict):
                target = e[key].get('elementId')
                if target in id_map:
                    e[key] = {**e[key], 'elementId': id_map[target]}
                else:
                    e[key] = None

    x0, y0, _, _ = elements_bbox(cloned)
    for e in cloned:
        e['x'] = round(e['x'] - x0, 4)
        e['y'] = round(e['y'] - y0, 4)
    return cloned


def normalize_group(elements, target_size=160.0):
    if not math.isfinite(target_size) or target_size < 0:
        raise ValueError(f'target_size 必须是有限的非负数：{target_size!r}')
    if target_size == 0:
        return elements
    x0, y0, x1, y1 = elements_bbox(elements)
    w = max(x1 - x0, 1e-6)
    h = max(y1 - y0, 1e-6)
    factor = min(target_size / w, target_size / h)
    for e in elements:
        e['x'] = round(e['x'] * factor, 4)
        e['y'] = round(e['y'] * factor, 4)
        pts = e.get('points') if e.get('type') in ('line', 'arrow', 'freedraw') else None
        if pts:
            scaled = [[round(px * factor, 4), round(py * factor, 4)] for px, py in pts]
            e['points'] = scaled
            xs = [p[0] for p in scaled]
            ys = [p[1] for p in scaled]
            e['width'] = round(max(xs) - min(xs), 4)
            e['height'] = round(max(ys) - min(ys), 4)
        else:
            e['width'] = round(e.get('width', 0) * factor, 4)
            e['height'] = round(e.get('height', 0) * factor, 4)
        if e.get('type') == 'text':
            e['fontSize'] = max(1, round((e.get('fontSize') or 16) * factor, 2))
            if 'baseline' in e and isinstance(e['baseline'], (int, float)):
                e['baseline'] = round(e['baseline'] * factor, 2)
    return elements


def layout_grid(groups, cols=None, cell_width=280, cell_height=300, start_x=0, start_y=0):
    n = len(groups)
    if n == 0:
        return []
    columns = max(1, int(cols)) if cols else max(1, math.ceil(math.sqrt(n)))
    placed = []
    for i, group in enumerate(groups):
        col = i % columns
        row = i // columns
        x0, y0, x1, y1 = elements_bbox(group)
        w = max(0.0, x1 - x0)
        offset_x = start_x + col * cell_width + max(0.0, (cell_width - w) / 2) - x0
        offset_y = start_y + row * cell_height - y0
        for e in group:
            e['x'] = round(e['x'] + offset_x, 4)
            e['y'] = round(e['y'] + offset_y, 4)
            placed.append(e)
    return placed


def make_scene(elements):
    return {
        'type': 'excalidraw',
        'version': 2,
        'source': 'https://excalidraw.com',
        'elements': elements,
        'appState': {'gridSize': 20, 'viewBackgroundColor': '#ffffff'},
        'files': {},
    }


def make_library(named_element_groups, rng=None, created=None):
    chooser = rng if rng is not None else random.SystemRandom()
    used_ids = set()
    items = []
    for spec in named_element_groups:
        els = clone_elements(spec['elements'], include_label=True, rng=chooser, used_ids=used_ids)
        items.append({
            'id': nanoid(20, chooser),
            'status': 'unpublished',
            'created': int(created) if created is not None else 1790006400000,
            'name': spec['name'],
            'elements': els,
        })
    return {
        'type': 'excalidrawlib',
        'version': 2,
        'source': 'https://excalidraw.com',
        'libraryItems': items,
    }


def write_json(path, data):
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return p
