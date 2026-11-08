"""Build editable pencil-style M5Stack and Switch 2 icons using stdlib only."""
import copy
import hashlib
import html
import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INK = '#292a28'
PAPER = '#ffffff'
SCREEN = '#f7f8f6'
METAL = '#f0f1ee'
CYAN = '#64aebb'
CORAL = '#df8a70'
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


def part(points, fill=PAPER, color=INK, width=1.15, strands=3, opacity=100):
    return dict(points=points, fill=fill, color=color, width=width,
                strands=strands, opacity=opacity)


def screen_lines(x, y, widths):
    return [part([(x, y + i * 11), (x + w, y + i * 11)], fill=None,
                 width=.9, strands=2, opacity=70)
            for i, w in enumerate(widths)]


def core_shape(slug):
    parts = [part(rounded_box(34, 23, 92, 112, 9)),
             part(rounded_box(36, 130, 88, 12, 3), fill=METAL)]
    if slug == 'core-basic':
        parts = [part(rounded_box(35, 25, 90, 105, 7)),
                 part(rounded_box(32, 126, 96, 16, 3), fill=METAL),
                 part(box(44, 36, 72, 48), fill=SCREEN),
                 part(rounded_box(30, 59, 6, 18, 2), fill=METAL, strands=2)]
        parts += [part(rounded_box(x, 98, 16, 12, 3), strands=2)
                  for x in (46, 72, 98)]
        parts += screen_lines(53, 50, [43, 31])
        return parts
    parts.append(part(rounded_box(41, 30, 78, 80 if slug == 'cores3' else 88, 5),
                      fill=SCREEN))
    parts += screen_lines(51, 46, [42, 30])
    if slug == 'core2':
        parts.append(part(rounded_box(30, 59, 6, 18, 2), fill=METAL, strands=2))
        parts += [part(oval(x, 109, 2.1, count=16), fill=PAPER, strands=1)
                  for x in (63, 80, 97)]
    else:
        parts.append(part(rounded_box(124, 59, 6, 18, 2), fill=METAL, strands=2))
        parts += [part(oval(80, 118, 4.1, count=20), fill=METAL, strands=2),
                  part(oval(94, 118, 1.7, count=12), strands=1),
                  part(oval(102, 118, 1.3, count=12), strands=1)]
    return parts


def coreink_shape():
    parts = [part(rounded_box(25, 43, 108, 82, 8)),
             part(rounded_box(37, 52, 61, 61, 3), fill=SCREEN),
             part(rounded_box(130, 63, 10, 31, 3), fill=METAL, strands=2),
             part(oval(112, 113, 3.3, count=18), strands=2)]
    parts += screen_lines(46, 66, [40, 33, 43, 25])
    parts += [part([(132, y), (138, y)], fill=None, width=.8, strands=1)
              for y in (72, 78, 84)]
    return parts


def paper_shape():
    parts = [part(rounded_box(48, 14, 66, 136, 7)),
             part(rounded_box(55, 23, 52, 108, 3), fill=SCREEN),
             part(rounded_box(111, 63, 9, 30, 3), fill=METAL, strands=2),
             part(rounded_box(73, 143, 15, 4, 1), fill=METAL, strands=1)]
    parts += screen_lines(63, 42, [34, 29, 36, 31, 22])
    parts += [part([(113, y), (118, y)], fill=None, width=.8, strands=1)
              for y in (72, 78, 84)]
    return parts


def stick_shape():
    parts = [part(rounded_box(57, 24, 48, 116, 7)),
             part(rounded_box(64, 34, 34, 57, 3), fill=SCREEN),
             part(oval(81, 108, 7, count=28), fill=METAL, strands=2),
             part(rounded_box(103, 61, 6, 17, 2), fill=METAL, strands=2)]
    parts += [part([(x, 18), (x, 24)], fill=None, width=1, strands=2)
              for x in (66, 73.5, 81, 88.5, 96)]
    parts += screen_lines(70, 48, [21, 16])
    parts.append(part([(72, 133), (90, 133)], fill=None, width=.8, strands=1))
    return parts


def atom_base():
    return [part(rounded_box(43, 35, 74, 84, 9)),
            part(rounded_box(42, 114, 76, 15, 3), fill=METAL)] + [
        part([(x, 129), (x, 136)], fill=None, width=1, strands=2)
        for x in (50, 65, 80, 95, 110)]


def atom_matrix_shape():
    parts = atom_base()
    parts.append(part(rounded_box(49, 43, 62, 62, 5), fill=SCREEN))
    dots = [part(oval(56 + col * 12, 50 + row * 11, 2.25, count=14),
                 fill=METAL, width=.8, strands=1)
            for row in range(5) for col in range(5)]
    assert len(dots) == 25
    return parts + dots


def atoms3_shape():
    return atom_base() + [
        part(rounded_box(52, 44, 56, 45, 5), fill=SCREEN),
        part(rounded_box(52, 94, 56, 17, 4), fill=METAL, strands=2),
        part(oval(80, 102.5, 3.2, count=16), strands=1),
    ] + screen_lines(61, 57, [37, 25])


def stamps3_shape():
    parts = [part(box(55, 24, 50, 112)),
             part(rounded_box(61, 29, 38, 22, 2), fill=METAL, strands=2),
             part(rounded_box(62, 58, 36, 48, 4), fill=METAL),
             part([(64, 39), (70, 34), (77, 42), (84, 34), (96, 39)],
                  fill=None, width=.85, strands=2)]
    pads = [part(oval(x, y, 4.4, count=18), fill=PAPER, width=.9, strands=1)
            for x in (55, 105) for y in (43, 60, 77, 94, 111)]
    assert len(pads) == 10
    parts += pads
    parts += [part([(69, 94), (81, 66)], fill=None, width=.75, strands=1, opacity=55),
              part([(77, 99), (89, 71)], fill=None, width=.75, strands=1, opacity=55),
              part(oval(68, 122, 2.3, count=14), fill=METAL, strands=1),
              part(oval(92, 122, 2.3, count=14), fill=METAL, strands=1)]
    return parts


def dial_shape():
    parts = [part(rounded_box(31, 24, 98, 112, 8)),
             part(oval(80, 75, 43, count=64), fill=METAL, width=1.3),
             part(oval(80, 75, 33, count=64), fill=SCREEN, width=1.2),
             part(oval(80, 126, 3.5, count=18), strands=2)]
    for i in range(12):
        angle = 2 * math.pi * i / 12
        parts.append(part([(80 + 36 * math.cos(angle), 75 + 36 * math.sin(angle)),
                           (80 + 40 * math.cos(angle), 75 + 40 * math.sin(angle))],
                          fill=None, width=.8, strands=1, opacity=75))
    parts += [part(oval(80, 75, 19, start=1.12 * math.pi, end=1.88 * math.pi, count=24),
                   fill=None, width=.9, strands=2),
              part([(80, 75), (91, 65)], fill=None, width=1, strands=2),
              part(oval(80, 75, 2.4, count=14), fill=PAPER, strands=1)]
    return parts


def cardputer_shape():
    parts = [part(rounded_box(16, 30, 128, 102, 7)),
             part(rounded_box(43, 38, 74, 29, 3), fill=SCREEN),
             part(oval(28, 40, 2.4, count=14), fill=METAL, strands=1)]
    keys = [part(rounded_box(24 + col * 8, 75 + row * 11, 5.8, 7, 1, steps=2),
                 fill=PAPER, width=.65, strands=1)
            for row in range(4) for col in range(14)]
    assert len(keys) == 56
    return parts + keys + screen_lines(51, 51, [43])


def tab5_shape():
    return [part(rounded_box(15, 38, 130, 88, 8)),
            part(rounded_box(23, 47, 114, 64, 3), fill=SCREEN),
            part(oval(80, 42.5, 2, count=14), fill=METAL, strands=1),
            part(rounded_box(143, 57, 5, 15, 2), fill=METAL, strands=2),
            part(rounded_box(143, 79, 5, 15, 2), fill=METAL, strands=2),
        ] + screen_lines(34, 65, [59, 43])


def switch2_shape():
    parts = [part(rounded_box(10, 47, 27, 62, 11)),
             part(rounded_box(123, 47, 27, 62, 11)),
             part(rounded_box(34, 50, 92, 56, 5)),
             part(rounded_box(40, 54, 80, 45, 3), fill=SCREEN)]
    parts += screen_lines(51, 66, [43, 29])
    parts += [part(oval(23.5, 65, 6.5, count=28), fill=PAPER, color=CYAN, width=1.4, strands=2),
              part(oval(23.5, 65, 3.8, count=22), fill=METAL, strands=2),
              part(oval(136.5, 88, 6.5, count=28), fill=PAPER, color=CORAL, width=1.4, strands=2),
              part(oval(136.5, 88, 3.8, count=22), fill=METAL, strands=2)]
    parts += [part(oval(x, y, 2.25, count=14), fill=METAL, width=.75, strands=1)
              for x, y in [(23.5, 81), (23.5, 93), (17.5, 87), (29.5, 87),
                           (136.5, 59), (136.5, 71), (130.5, 65), (142.5, 65)]]
    parts += [part(rounded_box(20.5, 99, 6, 5, 1), fill=METAL, width=.7, strands=1),
              part(rounded_box(133.5, 99, 6, 5, 1), fill=METAL, width=.7, strands=1),
              part([(17, 54), (23, 54)], fill=None, width=.9, strands=2),
              part([(139, 53), (145, 53)], fill=None, width=.9, strands=2),
              part([(142, 50), (142, 56)], fill=None, width=.9, strands=2),
              part([(36.5, 58), (36.5, 98)], fill=None, color=CYAN, width=1, strands=2, opacity=75),
              part([(123.5, 58), (123.5, 98)], fill=None, color=CORAL, width=1, strands=2, opacity=75)]
    return parts


def convex_hull(points):
    ordered = sorted(set(points))
    if len(ordered) <= 1:
        return ordered

    def cross(origin, a, b):
        return ((a[0] - origin[0]) * (b[1] - origin[1])
                - (a[1] - origin[1]) * (b[0] - origin[0]))

    lower = []
    for point in ordered:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper = []
    for point in reversed(ordered):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    hull = lower[:-1] + upper[:-1]
    return hull + [hull[0]]


def extrude_bodies(parts, bodies, depth):
    dx, dy = depth
    for index in sorted(bodies, reverse=True):
        body = parts[index]
        front = body['points']
        back = [(x + dx, y + dy) for x, y in front]
        side = part(convex_hull(front + back), fill=METAL, width=1, strands=2)
        anchors = []
        if dx:
            anchors.append((max if dx > 0 else min)(front, key=lambda p: p[0]))
        if dy:
            anchors.append((max if dy > 0 else min)(front, key=lambda p: p[1]))
        connectors = [part([point, (point[0] + dx, point[1] + dy)], fill=None,
                           width=.75, strands=1, opacity=65)
                      for point in anchors]
        parts[index:index + 1] = [side] + connectors + [body]
    return parts


VIEWS = {
    'core-basic': dict(angle=-2, depth=(5, -4), bodies=[0], sx=.96, sy=.96, shear=0),
    'core2': dict(angle=-8, depth=(9, -7), bodies=[0], sx=.94, sy=.94, shear=-.04),
    'cores3': dict(angle=7, depth=(-9, -6), bodies=[0], sx=.94, sy=.94, shear=.04),
    'coreink': dict(angle=-5, depth=(8, -8), bodies=[0], sx=.94, sy=.88, shear=.08),
    'paper': dict(angle=6, depth=(7, -5), bodies=[0], sx=.93, sy=.93, shear=-.05),
    'stickc-plus2': dict(angle=-10, depth=(-6, -5), bodies=[0], sx=.96, sy=.93, shear=.04),
    'atom-matrix': dict(angle=8, depth=(8, -8), bodies=[0], sx=.95, sy=.84, shear=-.08),
    'atoms3': dict(angle=-7, depth=(-7, -7), bodies=[0], sx=.96, sy=.88, shear=.06),
    'stamps3': dict(angle=-12, depth=(2, -3), bodies=[0], sx=.96, sy=.90, shear=-.08),
    'dial': dict(angle=6, depth=(8, -8), bodies=[0], sx=.96, sy=.84, shear=.08),
    'cardputer': dict(angle=-5, depth=(8, -7), bodies=[0], sx=.91, sy=.80, shear=-.08),
    'tab5': dict(angle=7, depth=(8, -6), bodies=[0], sx=.88, sy=.82, shear=.06),
    'switch2': dict(angle=-4, depth=(4, -3), bodies=[2], sx=.94, sy=.96, shear=-.03),
}


def view_parts(slug, parts):
    view = VIEWS[slug]
    parts = extrude_bodies(parts, view['bodies'], view['depth'])
    angle = math.radians(view['angle'])
    cosine, sine = math.cos(angle), math.sin(angle)
    transformed = []
    for shape in parts:
        points = []
        for x, y in shape['points']:
            x = (x - 80) * view['sx']
            y = (y - 80) * view['sy']
            x += view['shear'] * y
            points.append((80 + x * cosine - y * sine,
                           80 + x * sine + y * cosine))
        transformed.append(dict(shape, points=points))
    return transformed


SHAPES = {
    'core-basic': lambda: core_shape('core-basic'),
    'core2': lambda: core_shape('core2'),
    'cores3': lambda: core_shape('cores3'),
    'coreink': coreink_shape,
    'paper': paper_shape,
    'stickc-plus2': stick_shape,
    'atom-matrix': atom_matrix_shape,
    'atoms3': atoms3_shape,
    'stamps3': stamps3_shape,
    'dial': dial_shape,
    'cardputer': cardputer_shape,
    'tab5': tab5_shape,
    'switch2': switch2_shape,
}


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
    if len(label) > 11:
        return 15
    if len(label) > 9:
        return 17
    return 20


def icon(slug, brief):
    group = f'device-{slug}'
    parts = view_parts(slug, SHAPES[slug]())
    elements = [line(box(0, 0, 160, 160), f'{group}-paper', group,
                     'transparent', 0, fill=PAPER)]
    elements += hatch(group, brief['accentColor'])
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
    text = base(f'{group}-label', group)
    size = label_size(label)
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


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')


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
        fill = element['backgroundColor']
        stroke = element['strokeColor']
        parts.append(f'<polyline points="{points}" fill="{fill}" stroke="{stroke}" '
                     f'stroke-width="{element["strokeWidth"]}" opacity="{element["opacity"] / 100}" '
                     'stroke-linejoin="round" stroke-linecap="round"/>')
    return ''.join(parts)


def svg(elements):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-5 -5 170 205">'
            '<rect x="-5" y="-5" width="170" height="205" fill="#ffffff"/>'
            + svg_body(elements) + '</svg>')


def contact_sheet(items):
    cells = []
    for i, item in enumerate(items):
        x = 335 if i == len(items) - 1 else (i % 4) * 210 + 20
        y = (i // 4) * 235 + 10
        cells.append(f'<g transform="translate({x} {y})">{svg_body(item["elements"])}</g>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 940">'
            '<rect width="840" height="940" fill="#faf9f6"/>'
            + ''.join(cells) + '</svg>')


def render_png(svg_path, png_path, width):
    executable = shutil.which('rsvg-convert')
    if executable:
        subprocess.run([executable, '-w', str(width), str(svg_path), '-o', str(png_path)],
                       check=True)
        return 'rsvg-convert'
    return None


def main():
    brief_paths = sorted((ROOT / 'data/briefs').glob('*.json'))
    briefs = {path.stem: json.loads(path.read_text()) for path in brief_paths}
    assert set(briefs) == set(SHAPES), (set(briefs), set(SHAPES))
    accents = {
        'core-basic': '#e99a59', 'core2': '#df819e', 'cores3': '#79a6c9',
        'coreink': '#a38bd5', 'paper': '#8ba87c', 'stickc-plus2': '#d6b657',
        'atom-matrix': '#66aaa2', 'atoms3': '#74a9cf', 'stamps3': '#c98d6c',
        'dial': '#d88693', 'cardputer': '#9b8dc1', 'tab5': '#7c9ab8',
        'switch2': '#cf9488',
    }
    for slug, brief in briefs.items():
        brief['accentColor'] = accents[slug]
    (ROOT / 'output').mkdir(parents=True, exist_ok=True)
    (ROOT / 'assets').mkdir(parents=True, exist_ok=True)
    order = list(SHAPES)
    items = [icon(slug, briefs[slug]) for slug in order]
    sheet = []
    renderers = set()
    for i, item in enumerate(items):
        slug = order[i]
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
    dump(ROOT / 'output' / 'm5stack-switch2.excalidrawlib',
         dict(type='excalidrawlib', version=2, source='https://excalidraw.com',
              libraryItems=items))
    dump(ROOT / 'output' / 'icon-sheet.excalidraw', scene(sheet))
    sheet_svg = ROOT / 'assets' / 'icon-sheet.svg'
    sheet_svg.write_text(contact_sheet(items))
    renderer = render_png(sheet_svg, ROOT / 'assets' / 'icon-sheet.png', 1680)
    if renderer:
        renderers.add(renderer)
    small_renderer = render_png(sheet_svg, ROOT / 'assets' / 'icon-sheet-small.png', 464)
    if small_renderer:
        renderers.add(small_renderer)
    cards = ''.join(
        f'<article><a href="{slug}.excalidraw" download><img src="../assets/{slug}.svg" '
        f'alt="{html.escape(briefs[slug]["component"])} pencil icon"></a>'
        f'<a class="png" href="../assets/{slug}.png" download>PNG</a></article>'
        for slug in order)
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>M5Stack + Switch 2 pencil icons</title><style>*{box-sizing:border-box}body{margin:0;background:#faf9f6;color:#292a28;font:16px/1.6 system-ui}main{max-width:1120px;margin:auto;padding:38px 26px}h1{font-size:30px;margin:6px 0}p{color:#686c66}a{color:#42664a}nav{display:flex;gap:22px;flex-wrap:wrap;margin:18px 0}.icons{display:grid;grid-template-columns:repeat(4,1fr);gap:22px;margin-top:28px}.icons article{margin:0;background:white;border-radius:4px}.icons img{display:block;width:100%}.png{display:block;text-align:center;font-size:12px;margin:-22px 0 10px;position:relative}@media(max-width:700px){.icons{grid-template-columns:repeat(2,1fr);gap:14px}}</style><main><small>12 M5STACK CONTROLLERS + NINTENDO SWITCH 2</small><h1>Hardware pencil icons</h1><p>Editable native lines, white device silhouettes and colored pencil hatching. Select an icon to download its Excalidraw scene.</p><nav><a href="m5stack-switch2.excalidrawlib" download>Download Excalidraw library</a><a href="icon-sheet.excalidraw" download>Download editable sheet</a><a href="../assets/icon-sheet.png" download>Download PNG overview</a></nav><div class="icons">''' + cards + '</div><p>Scope: main controllers and complete devices, not expansion modules or accessories. Product names and designs remain the property of their respective owners.</p></main></html>'
    (ROOT / 'output' / 'index.html').write_text(page)
    ids = [element['id'] for element in sheet]
    assert len(ids) == len(set(ids))
    assert len(items) == 13
    assert all(element['type'] in ('line', 'text') for element in sheet)
    assert all(math.isfinite(element[key]) for element in sheet
               for key in ('x', 'y', 'width', 'height'))
    assert all(element['width'] >= 0 and element['height'] >= 0 for element in sheet)
    assert all(element['fontFamily'] == 5 for element in sheet if element['type'] == 'text')
    for item in items:
        assert item['elements'][0]['points'] == [[0, 0], [160, 0], [160, 160], [0, 160], [0, 0]]
        assert all(element['groupIds'] == [item['id']] for element in item['elements'])
    links = re.findall(r'(?:href|src)="([^"]+)"', page)
    assert all((ROOT / 'output' / link).resolve().exists() for link in links)
    assert not re.search(r'[\u4e00-\u9fff]', page)
    report = dict(items=len(items), m5stack=12, switch2=1,
                  elements={item['name']: len(item['elements']) for item in items},
                  totalElements=len(sheet), previewLinks=len(links), embeddedImages=0,
                  uniqueIds=True, finiteGeometry=True, squareBase=True, grouping=True,
                  englishOnlyPreview=True, pngRenderers=sorted(renderers),
                  atomMatrixLeds=25, cardputerKeys=56, stampSidePads=10)
    dump(ROOT / 'data' / 'validation.json', report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
