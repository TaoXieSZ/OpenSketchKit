"""Shared deterministic pencil geometry for the Switch classics icon set."""
import hashlib
import html
import math
import random
import shutil
import subprocess

INK = '#292a28'
PAPER = '#ffffff'
SCREEN = '#f7f8f6'
METAL = '#f0f1ee'
CREATED = 1790006400000


def box(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


def rounded_box(x, y, w, h, r, steps=5):
    points = [(x + r, y), (x + w - r, y)]
    corners = [
        (x + w - r, y + r, -math.pi / 2, 0),
        (x + w - r, y + h - r, 0, math.pi / 2),
        (x + r, y + h - r, math.pi / 2, math.pi),
        (x + r, y + r, math.pi, 3 * math.pi / 2),
    ]
    for cx, cy, start, end in corners:
        for i in range(steps + 1):
            angle = start + (end - start) * i / steps
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    points.append(points[0])
    return points


def oval(cx, cy, rx, ry=None, start=0, end=2 * math.pi, count=48):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(start + (end - start) * i / count),
             cy + ry * math.sin(start + (end - start) * i / count))
            for i in range(count + 1)]


def bezier(a, b, c, d, count=36):
    return [tuple((1 - t) ** 3 * a[k] + 3 * (1 - t) ** 2 * t * b[k]
                  + 3 * (1 - t) * t * t * c[k] + t ** 3 * d[k]
                  for k in (0, 1)) for t in (i / count for i in range(count + 1))]


def part(points, fill=PAPER, color=INK, width=1.15, strands=3, opacity=100):
    return dict(points=points, fill=fill, color=color, width=width,
                strands=strands, opacity=opacity)


def strokes(lines, width=.85, strands=2, opacity=75, color=INK):
    return [part(points, fill=None, color=color, width=width,
                 strands=strands, opacity=opacity) for points in lines]


def transform(parts, view):
    angle = math.radians(view.get('angle', 0))
    cosine, sine = math.cos(angle), math.sin(angle)
    sx, sy = view.get('sx', 1), view.get('sy', 1)
    shear = view.get('shear', 0)
    transformed = []
    for shape in parts:
        points = []
        for x, y in shape['points']:
            x = (x - 80) * sx
            y = (y - 80) * sy
            x += shear * y
            points.append((80 + x * cosine - y * sine,
                           80 + x * sine + y * cosine))
        transformed.append(dict(shape, points=points))
    return transformed


def base(ident, group):
    seed = int(hashlib.sha256(ident.encode()).hexdigest()[:7], 16)
    return dict(id=ident, type='line', x=0, y=0, width=0, height=0, angle=0,
                strokeColor=INK, backgroundColor='transparent', fillStyle='solid',
                strokeWidth=1, strokeStyle='solid', roughness=0, opacity=100,
                groupIds=[group], frameId=None, roundness=None, seed=seed, version=1,
                versionNonce=seed, isDeleted=False, boundElements=None,
                updated=CREATED, link=None, locked=False)


def line(points, ident, group, color=INK, width=1, opacity=100, fill='transparent'):
    element = base(ident, group)
    x, y = points[0]
    element.update(x=x, y=y,
                   width=max(p[0] for p in points) - min(p[0] for p in points),
                   height=max(p[1] for p in points) - min(p[1] for p in points),
                   points=[[round(a - x, 3), round(b - y, 3)] for a, b in points],
                   strokeColor=color, strokeWidth=width, opacity=opacity,
                   backgroundColor=fill, startBinding=None, endBinding=None,
                   startArrowhead=None, endArrowhead=None, lastCommittedPoint=None)
    return element


def pencil(points, ident, group, width=1.15, strands=3, color=INK, opacity=100):
    rng = random.Random(ident)
    elements = []
    for strand in range(strands):
        sampled = []
        for a, b in zip(points, points[1:]):
            count = max(1, math.ceil(math.dist(a, b) / 3.5))
            for i in range(count):
                t = i / count
                sampled.append((a[0] + (b[0] - a[0]) * t + rng.uniform(-.25, .25),
                                a[1] + (b[1] - a[1]) * t + rng.uniform(-.25, .25)))
        sampled.append((points[-1][0] + rng.uniform(-.18, .18),
                        points[-1][1] + rng.uniform(-.18, .18)))
        if points[0] == points[-1]:
            sampled[-1] = sampled[0]
        elements.append(line(sampled, f'{ident}-{strand}', group, color=color,
                             width=width if strand == 0 else width * .38,
                             opacity=opacity if strand == 0 else min(48, opacity)))
    return elements


def hatch(group, color):
    rng = random.Random(group)
    result = []
    frame = box(1.5, 1.5, 157, 157)
    for slope, spacing, opacity in [(-1.14, 2.6, 48), (.94, 10.5, 18)]:
        offset = -190.0
        while offset < 350:
            hits = []
            for a, b in zip(frame, frame[1:]):
                den = (b[1] - a[1]) - slope * (b[0] - a[0])
                if not den:
                    continue
                t = (slope * a[0] + offset - a[1]) / den
                if 0 <= t <= 1:
                    hits.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if len(hits) == 2 and math.dist(*hits) > 2:
                a, b = hits
                points = [a] + [(a[0] + (b[0] - a[0]) * t + rng.uniform(-.3, .3),
                                 a[1] + (b[1] - a[1]) * t + rng.uniform(-.3, .3))
                                for t in (.2, .4, .6, .8)] + [b]
                result.append(line(points, f'{group}-hatch-{len(result)}', group,
                                   color, rng.uniform(.42, .88),
                                   rng.randint(opacity - 8, opacity + 8)))
            offset += rng.uniform(spacing * .72, spacing * 1.28)
    return result


def label_size(label):
    if len(label) > 14:
        return 13
    if len(label) > 11:
        return 15
    if len(label) > 9:
        return 17
    return 20


def icon(slug, brief, parts, accent):
    group = f'game-{slug}'
    elements = [line(box(0, 0, 160, 160), f'{group}-paper', group,
                     'transparent', 0, fill=PAPER)]
    elements += hatch(group, accent)
    for i, shape in enumerate(parts):
        if shape['fill'] is not None:
            elements.append(line(shape['points'], f'{group}-fill-{i}', group,
                                 'transparent', 0, fill=shape['fill']))
    for i, shape in enumerate(parts):
        if shape['color'] is not None and shape['width'] > 0:
            elements += pencil(shape['points'], f'{group}-part-{i}', group,
                               shape['width'], shape['strands'], shape['color'],
                               shape['opacity'])
    elements += pencil(box(0, 0, 160, 160), f'{group}-frame', group, 1.4, 3)
    label = brief['label']
    size = label_size(label)
    text = base(f'{group}-label', group)
    text.update(type='text', x=0, y=167, width=160, height=size * 1.25,
                fontSize=size, fontFamily=5, text=label, originalText=label,
                textAlign='center', verticalAlign='top', containerId=None,
                autoResize=False, lineHeight=1.25)
    elements.append(text)
    return dict(id=group, name=brief['component'] + ' · Pencil', status='unpublished',
                created=CREATED, elements=elements)


def scene(elements):
    return dict(type='excalidraw', version=2, source='https://excalidraw.com',
                elements=elements,
                appState={'viewBackgroundColor': '#ffffff', 'gridSize': None}, files={})


def svg_body(elements):
    parts = []
    for element in elements:
        if element['type'] == 'text':
            parts.append(f'<text x="80" y="190" text-anchor="middle" fill="{INK}" '
                         f'font-family="Comic Sans MS, Chalkboard SE, cursive" '
                         f'font-size="{element["fontSize"]}">{html.escape(element["text"])}</text>')
            continue
        points = ' '.join(f'{x + element["x"]:.3f},{y + element["y"]:.3f}'
                          for x, y in element['points'])
        parts.append(f'<polyline points="{points}" fill="{element["backgroundColor"]}" '
                     f'stroke="{element["strokeColor"]}" stroke-width="{element["strokeWidth"]}" '
                     f'opacity="{element["opacity"] / 100}" stroke-linejoin="round" '
                     'stroke-linecap="round"/>')
    return ''.join(parts)


def svg(elements):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-5 -5 170 205">'
            '<rect x="-5" y="-5" width="170" height="205" fill="#ffffff"/>'
            + svg_body(elements) + '</svg>')


def contact_sheet(items):
    cells = []
    rows = math.ceil(len(items) / 4)
    remainder = len(items) % 4
    for i, item in enumerate(items):
        row = i // 4
        offset = (4 - remainder) * 105 if remainder and row == rows - 1 else 0
        x = (i % 4) * 210 + 20 + offset
        y = row * 235 + 10
        cells.append(f'<g transform="translate({x} {y})">{svg_body(item["elements"])}</g>')
    height = rows * 235
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 {height}">'
            f'<rect width="840" height="{height}" fill="#faf9f6"/>'
            + ''.join(cells) + '</svg>')


def render_png(svg_path, png_path, width):
    executable = shutil.which('rsvg-convert')
    if executable:
        subprocess.run([executable, '-w', str(width), str(svg_path), '-o', str(png_path)],
                       check=True)
        return 'rsvg-convert'
    return None
