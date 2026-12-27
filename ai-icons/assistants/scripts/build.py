"""Build hand-drawn native icons from pinned monochrome AI brand SVGs."""
import copy
import html
import json
import math
import re
import subprocess
from pathlib import Path

import contourpy
import numpy as np
from PIL import Image, ImageDraw

from pencil import (PAPER, contact_sheet, icon, part, render_png, scene, svg,
                    transform)

ROOT = Path(__file__).resolve().parents[1]
ORDER = ['chatgpt', 'claude', 'kimi', 'deepseek', 'gemini', 'grok',
         'copilot', 'meta-ai', 'qwen', 'doubao', 'yuanbao', 'perplexity']
ACCENTS = {
    'chatgpt': '#74a69b', 'claude': '#d99a78', 'kimi': '#799bc6',
    'deepseek': '#6f91c4', 'gemini': '#8b8fd0', 'grok': '#92989e',
    'copilot': '#c6a86c', 'meta-ai': '#7b9fca', 'qwen': '#8f7cc0',
    'doubao': '#75a9ae', 'yuanbao': '#80ad95', 'perplexity': '#6fa3a3',
}
VIEWS = {
    'chatgpt': dict(angle=-3, sx=1, sy=1), 'claude': dict(angle=4, sx=1, sy=1),
    'kimi': dict(angle=-4, sx=1, sy=1), 'deepseek': dict(angle=3, sx=1, sy=1),
    'gemini': dict(angle=-3, sx=1, sy=1), 'grok': dict(angle=4, sx=1, sy=1),
    'copilot': dict(angle=-4, sx=1, sy=1), 'meta-ai': dict(angle=3, sx=1, sy=1),
    'qwen': dict(angle=-3, sx=1, sy=1), 'doubao': dict(angle=4, sx=1, sy=1),
    'yuanbao': dict(angle=-4, sx=1, sy=1), 'perplexity': dict(angle=3, sx=1, sy=1),
}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')


def simplify(points, tolerance=.7):
    a = np.asarray(points, dtype=float)
    if len(a) < 3:
        return a.tolist()
    vector = a[-1] - a[0]
    length = np.linalg.norm(vector)
    distances = (np.linalg.norm(a - a[0], axis=1) if length == 0 else
                 np.abs(vector[0] * (a[:, 1] - a[0, 1])
                        - vector[1] * (a[:, 0] - a[0, 0])) / length)
    index = int(np.argmax(distances))
    if distances[index] <= tolerance:
        return [a[0].tolist(), a[-1].tolist()]
    return simplify(a[:index + 1], tolerance)[:-1] + simplify(a[index:], tolerance)


def area(points):
    return abs(sum(points[i][0] * points[(i + 1) % len(points)][1]
                   - points[(i + 1) % len(points)][0] * points[i][1]
                   for i in range(len(points))) / 2)


def trace(mask):
    padded = np.pad(mask.astype(float), 1)
    paths = contourpy.contour_generator(z=padded).lines(.5)
    result = []
    for path in paths:
        path -= 1
        middle = len(path) // 2
        reduced = simplify(path[:middle + 1])[:-1] + simplify(path[middle:])
        if len(reduced) >= 4 and area(reduced) >= 8:
            result.append(reduced)
    return result


def ink_mask(path):
    pixels = np.asarray(Image.open(path).convert('RGBA'), dtype=float) / 255
    return pixels[:, :, 3] * (1 - pixels[:, :, :3].min(axis=2)) > .12


def coverage(mask, contours):
    restored = np.zeros_like(mask, dtype=bool)
    for points in contours:
        image = Image.new('1', (mask.shape[1], mask.shape[0]))
        ImageDraw.Draw(image).polygon([(round(x), round(y)) for x, y in points], fill=1)
        restored ^= np.asarray(image, dtype=bool)
    union = np.count_nonzero(restored | mask)
    return np.count_nonzero(restored & mask) / union if union else 1


def normalize(contours):
    all_points = np.asarray([point for path in contours for point in path], dtype=float)
    low, high = all_points.min(axis=0), all_points.max(axis=0)
    scale = 112 / max(high - low)
    center = (low + high) / 2
    return [[(80 + (x - center[0]) * scale, 77 + (y - center[1]) * scale)
             for x, y in path] for path in contours]


def source_contours(slug):
    source = ROOT / 'assets/source-svg' / f'{slug}.svg'
    rendered = ROOT / 'assets/source-png' / f'{slug}.png'
    rendered.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['rsvg-convert', '-w', '512', str(source), '-o', str(rendered)],
                   check=True)
    mask = ink_mask(rendered)
    if not mask.any():
        raise ValueError(f'Blank source: {slug}')
    contours = trace(mask)
    score = coverage(mask, contours)
    if score < .95:
        raise ValueError(f'Geometry mismatch {slug}: {score:.4f}')
    return normalize(contours), score


def main():
    briefs = {path.stem: json.loads(path.read_text())
              for path in (ROOT / 'data/briefs').glob('*.json')}
    assert set(briefs) == set(ORDER)
    (ROOT / 'output').mkdir(parents=True, exist_ok=True)
    items, details = [], {}
    for slug in ORDER:
        contours, score = source_contours(slug)
        parts = [part(path, fill=PAPER, width=1.05, strands=2) for path in contours]
        parts = transform(parts, VIEWS[slug])
        item = icon(slug, briefs[slug], parts, ACCENTS[slug])
        items.append(item)
        details[slug] = dict(contours=len(contours),
                             points=sum(len(path) for path in contours),
                             elements=len(item['elements']), sourceIoU=round(score, 5))
    sheet, renderers = [], set()
    for i, item in enumerate(items):
        slug = ORDER[i]
        dump(ROOT / 'output' / f'{slug}.excalidraw', scene(item['elements']))
        svg_path = ROOT / 'assets' / f'{slug}.svg'
        svg_path.write_text(svg(item['elements']))
        renderer = render_png(svg_path, ROOT / 'assets' / f'{slug}.png', 512)
        if renderer:
            renderers.add(renderer)
        for element in copy.deepcopy(item['elements']):
            element['x'] += (i % 4) * 210
            element['y'] += (i // 4) * 235
            sheet.append(element)
    dump(ROOT / 'output/ai-assistants.excalidrawlib',
         dict(type='excalidrawlib', version=2, source='https://excalidraw.com', libraryItems=items))
    dump(ROOT / 'output/icon-sheet.excalidraw', scene(sheet))
    sheet_svg = ROOT / 'assets/icon-sheet.svg'
    sheet_svg.write_text(contact_sheet(items))
    for filename, width in [('icon-sheet.png', 1680), ('icon-sheet-small.png', 464)]:
        renderer = render_png(sheet_svg, ROOT / 'assets' / filename, width)
        if renderer:
            renderers.add(renderer)
    cards = ''.join(
        f'<article><a href="{slug}.excalidraw" download><img src="../assets/{slug}.svg" '
        f'alt="{html.escape(briefs[slug]["component"])} pencil icon"></a>'
        f'<a class="png" href="../assets/{slug}.png" download>PNG</a></article>'
        for slug in ORDER)
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI assistant pencil icons</title><style>*{box-sizing:border-box}body{margin:0;background:#faf9f6;color:#292a28;font:16px/1.6 system-ui}main{max-width:1120px;margin:auto;padding:38px 26px}h1{font-size:30px;margin:6px 0}p{color:#686c66}a{color:#42664a}nav{display:flex;gap:22px;flex-wrap:wrap;margin:18px 0}.icons{display:grid;grid-template-columns:repeat(4,1fr);gap:22px;margin-top:28px}.icons article{margin:0;background:white;border-radius:4px}.icons img{display:block;width:100%}.png{display:block;text-align:center;font-size:12px;margin:-22px 0 10px;position:relative}@media(max-width:700px){.icons{grid-template-columns:repeat(2,1fr);gap:14px}}</style><main><small>12 AI ASSISTANTS / MODEL BRANDS</small><h1>AI pencil icons</h1><p>Accurate monochrome brand contours, editable native lines and colored pencil hatching. Select an icon to download its Excalidraw scene.</p><nav><a href="ai-assistants.excalidrawlib" download>Download Excalidraw library</a><a href="icon-sheet.excalidraw" download>Download editable sheet</a><a href="../assets/icon-sheet.png" download>Download PNG overview</a></nav><div class="icons">''' + cards + '</div><p>Unofficial hand-drawn adaptations. Brand names and logos remain the property of their respective owners.</p></main></html>'
    (ROOT / 'output/index.html').write_text(page)
    ids = [element['id'] for element in sheet]
    assert len(ids) == len(set(ids)) and len(items) == 12
    assert all(element['type'] in ('line', 'text') for element in sheet)
    assert all(math.isfinite(element[key]) for element in sheet
               for key in ('x', 'y', 'width', 'height'))
    assert all(element['width'] >= 0 and element['height'] >= 0 for element in sheet)
    for item in items:
        assert all(element['groupIds'] == [item['id']] for element in item['elements'])
    links = re.findall(r'(?:href|src)="([^"]+)"', page)
    assert all((ROOT / 'output' / link).resolve().exists() for link in links)
    report = dict(items=12, totalElements=len(sheet), details=details,
                  minimumSourceIoU=min(item['sourceIoU'] for item in details.values()),
                  previewLinks=len(links), embeddedImages=0, uniqueIds=True,
                  finiteGeometry=True, grouping=True, pngRenderers=sorted(renderers))
    dump(ROOT / 'data/validation.json', report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
