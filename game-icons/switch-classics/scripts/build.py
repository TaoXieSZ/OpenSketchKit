"""Build editable Nintendo Switch and Switch 2 game pictograms."""
import copy
import html
import json
import math
import re
from pathlib import Path

from pencil import (INK, METAL, PAPER, bezier, box, contact_sheet, icon, oval,
                    part, render_png, rounded_box, scene, strokes, svg, transform)

ROOT = Path(__file__).resolve().parents[1]


def diamond(cx, cy, rx, ry=None):
    ry = rx if ry is None else ry
    return [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy), (cx, cy - ry)]


def shield(x=48, y=40, w=64, h=86):
    return [(x, y), (x + w, y), (x + w - 4, y + h * .65),
            (x + w / 2, y + h), (x + 4, y + h * .65), (x, y)]


def fire_emblem_shape():
    parts = [part(shield()), part(shield(55, 47, 50, 68), fill=None, width=.75, strands=2),
             part([(65, 34), (95, 34)], fill=None, width=1.2, strands=2)]
    parts += [part(diamond(x, 55, 3.5), fill=METAL, width=.75, strands=1)
              for x in (64, 80, 96)]
    parts += [part([(108, 26), (99, 42), (77, 103), (70, 107), (72, 96), (94, 36), (108, 26)],
                   fill=PAPER, width=1.15, strands=2),
              part([(62, 98), (82, 111)], fill=None, width=2, strands=2),
              part([(71, 106), (64, 119)], fill=None, width=3, strands=2),
              part(diamond(63, 121, 3.5), fill=METAL, strands=2),
              part(oval(80, 83, 16, 10, start=.1 * math.pi, end=.9 * math.pi, count=20),
                   fill=None, width=.75, strands=2, opacity=60)]
    return parts


def fire_emblem_fortunes_weave_shape():
    parts = [part([(80, 17), (86, 48), (83, 113), (80, 133),
                   (77, 113), (74, 48), (80, 17)], fill=PAPER, width=1.2),
             part(oval(80, 32, 2.7, 7, count=20), fill=PAPER, strands=2),
             part(diamond(80, 137, 3.5), fill=METAL, strands=2)]
    threads = [
        (bezier((31, 44), (57, 27), (101, 61), (129, 94)), '#b67c87'),
        (bezier((31, 108), (58, 127), (99, 87), (129, 43)), '#c49b5e'),
        (bezier((27, 76), (55, 49), (104, 116), (133, 75)), '#7e99b2'),
        (bezier((43, 126), (54, 87), (105, 103), (118, 27)), '#8aa07b'),
    ]
    parts += [part(points, fill=None, color=color, width=1.45, strands=2, opacity=88)
              for points, color in threads]
    parts += [part(diamond(x, y, 4.2), fill=PAPER, color=color, width=1, strands=2)
              for (x, y), color in zip([(31, 44), (129, 43), (133, 75), (43, 126)],
                                       ['#b67c87', '#c49b5e', '#7e99b2', '#8aa07b'])]
    return parts


def zelda_botw_shape():
    return [
        part([(74, 54), (86, 54), (84, 110), (80, 123), (76, 110), (74, 54)], fill=PAPER),
        part([(48, 38), (69, 49), (80, 40), (91, 49), (112, 38),
              (104, 58), (88, 57), (80, 65), (72, 57), (56, 58), (48, 38)],
             fill=METAL, width=1.15, strands=2),
        part(rounded_box(75, 20, 10, 23, 3), fill=METAL, strands=2),
        part(diamond(80, 18, 6, 5), fill=PAPER, strands=2),
        part([(45, 121), (115, 121), (105, 138), (55, 138), (45, 121)], fill=METAL),
        *strokes([[(62, 129), (76, 129)], [(88, 132), (99, 132)]], width=.75, strands=1),
    ]


def spiral(cx, cy):
    points = []
    for i in range(65):
        t = i / 64
        angle = 4 * math.pi * t
        radius = 2 + 18 * t
        points.append((cx + radius * math.cos(angle), cy + radius * .35 * math.sin(angle)))
    return points


def zelda_totk_shape():
    parts = [part(oval(80, 58, 48, 15), fill=PAPER),
             part([(34, 58), (126, 58), (114, 82), (98, 91), (82, 126),
                   (68, 97), (47, 86), (34, 58)], fill=METAL),
             part(spiral(81, 55), fill=None, width=1, strands=2),
             part(diamond(48, 137, 7, 5), fill=PAPER, strands=2),
             part(diamond(116, 126, 6, 4), fill=PAPER, strands=2),
             part([(59, 51), (59, 39)], fill=None, width=.9, strands=2),
             part(bezier((59, 43), (48, 43), (47, 34), (55, 34)), fill=None, width=.9, strands=2),
             part(bezier((59, 41), (70, 40), (71, 32), (63, 32)), fill=None, width=.9, strands=2),
             *strokes([[(53, 77), (69, 84)], [(95, 77), (108, 72)]], width=.75, strands=1, opacity=55)]
    return parts


def mario_odyssey_shape():
    crown = oval(78, 80, 42, 39, start=math.pi, end=2 * math.pi) + [(36, 80)]
    brim = (bezier((32, 79), (52, 72), (105, 72), (126, 81))
            + bezier((126, 81), (108, 95), (50, 96), (29, 88)) + [(32, 79)])
    return [part(crown, fill=PAPER), part(brim, fill=METAL),
            part(oval(65, 67, 5, 8), fill=PAPER, strands=2),
            part(oval(91, 67, 5, 8), fill=PAPER, strands=2),
            part(oval(65, 68, 1.8, 3.5, count=16), fill=INK, width=.6, strands=1),
            part(oval(91, 68, 1.8, 3.5, count=16), fill=INK, width=.6, strands=1),
            *strokes([[(40, 86), (66, 88)], [(43, 54), (48, 48)]], width=.8, strands=1, opacity=60)]


def mario_kart_shape():
    parts = [part([(111, 77), (110, 24)], fill=None, width=1.3, strands=2),
             part(box(110, 24, 29, 22), fill=PAPER, width=.9, strands=2)]
    for row in range(2):
        for col in range(4):
            if (row + col) % 2 == 0:
                parts.append(part(box(110 + col * 7.25, 24 + row * 11, 7.25, 11),
                                  fill=INK, color=None, width=0, strands=1))
    parts += [part(rounded_box(62, 45, 27, 32, 5), fill=METAL),
              part(oval(96, 59, 10, 8, count=24), fill=PAPER, strands=2),
              part([(35, 81), (51, 68), (90, 68), (113, 81), (124, 98),
                    (35, 98), (35, 81)], fill=PAPER),
              part(oval(52, 106, 13, count=32), fill=METAL),
              part(oval(109, 106, 13, count=32), fill=METAL),
              part(oval(52, 106, 5, count=20), fill=PAPER, strands=2),
              part(oval(109, 106, 5, count=20), fill=PAPER, strands=2),
              *strokes([[(25, 84), (37, 84)], [(28, 91), (39, 91)]], width=1, strands=2)]
    return parts


def smash_shape():
    star = [(116, 22), (120, 32), (131, 35), (120, 39), (116, 50),
            (112, 39), (101, 35), (112, 32), (116, 22)]
    return [part(oval(80, 79, 48, count=64), fill=PAPER, width=1.3),
            part([(80, 31), (80, 127)], fill=None, width=2.4, strands=2),
            part([(31, 86), (129, 86)], fill=None, width=3.1, strands=2),
            part(star, fill=PAPER, width=1, strands=2),
            part(oval(80, 79, 37, start=.55 * math.pi, end=.92 * math.pi, count=20),
                 fill=None, width=.7, strands=1, opacity=55)]


def animal_crossing_shape():
    leaf = (bezier((39, 111), (20, 67), (55, 26), (111, 26))
            + [(105, 38), (125, 31)]
            + bezier((125, 31), (139, 72), (94, 126), (39, 111)))
    return [part(leaf, fill=PAPER),
            part(bezier((39, 111), (35, 122), (31, 128), (27, 132)), fill=None, width=2, strands=2),
            part([(40, 109), (113, 39)], fill=None, width=1.15, strands=2),
            *strokes([[(62, 87), (48, 65)], [(74, 76), (69, 51)],
                      [(73, 78), (100, 79)], [(87, 64), (113, 62)]], width=.85, strands=2)]


def pokemon_shape():
    parts = [part(shield(70, 34, 59, 94), fill=METAL),
             part([(122, 24), (117, 39), (48, 116), (42, 120), (45, 111),
                   (110, 32), (122, 24)], fill=PAPER, strands=2),
             part([(38, 108), (56, 123)], fill=None, width=2, strands=2),
             part(oval(74, 82, 38, count=56), fill=PAPER, width=1.3),
             part([(36, 82), (112, 82)], fill=None, width=2.2, strands=2),
             part(oval(74, 82, 11, count=28), fill=METAL, strands=2),
             part(oval(74, 82, 4, count=18), fill=PAPER, strands=1)]
    return parts


def splatoon_shape():
    body = [(80, 20), (113, 61), (105, 86), (97, 80), (97, 118),
            (87, 110), (82, 134), (75, 113), (63, 127), (62, 85),
            (52, 94), (45, 62), (80, 20)]
    return [part(body, fill=PAPER),
            part(rounded_box(54, 54, 52, 26, 11), fill=METAL, strands=2),
            part(oval(66, 67, 8, 5.5, count=24), fill=PAPER, strands=2),
            part(oval(94, 67, 8, 5.5, count=24), fill=PAPER, strands=2),
            part(oval(67, 67, 2, 3, count=14), fill=INK, width=.5, strands=1),
            part(oval(93, 67, 2, 3, count=14), fill=INK, width=.5, strands=1),
            part(diamond(33, 112, 5, 8), fill=METAL, strands=2),
            part(diamond(128, 104, 5, 8), fill=METAL, strands=2),
            part(oval(80, 43, 22, 8, start=math.pi, end=2 * math.pi, count=20),
                 fill=None, width=.75, strands=1, opacity=55)]


def xenoblade_shape():
    return [part([(80, 18), (96, 52), (92, 102), (68, 102), (64, 52), (80, 18)], fill=PAPER),
            part(oval(80, 91, 21, count=44), fill=METAL, width=1.25),
            part(oval(80, 91, 11, count=32), fill=PAPER, strands=2),
            part(rounded_box(75, 111, 10, 22, 3), fill=METAL, strands=2),
            part(diamond(80, 136, 6, 5), fill=PAPER, strands=2),
            *strokes([[(72, 48), (72, 68)], [(88, 40), (88, 63)],
                      [(76, 95), (85, 86)]], width=.85, strands=2)]


def metroid_shape():
    return [part(oval(80, 73, 47, 50, count=64), fill=PAPER),
            part(oval(34, 80, 10, 14, count=28), fill=METAL, strands=2),
            part(oval(126, 80, 10, 14, count=28), fill=METAL, strands=2),
            part([(46, 55), (114, 55), (109, 83), (80, 96), (51, 83), (46, 55)],
                 fill='#e9efef', width=1.2),
            part(rounded_box(65, 105, 30, 15, 4), fill=METAL, strands=2),
            *strokes([[(57, 65), (75, 59)], [(84, 115), (94, 115)]], width=.8, strands=1, opacity=60)]


def kirby_shape():
    pink, feet = '#f8e8ec', '#f2d8df'
    return [part(oval(52, 120, 22, 10, count=32), fill=feet),
            part(oval(108, 120, 22, 10, count=32), fill=feet),
            part(oval(38, 82, 12, 19, count=28), fill=pink),
            part(oval(122, 82, 12, 19, count=28), fill=pink),
            part(oval(80, 75, 43, count=56), fill=pink),
            part(oval(66, 67, 3.5, 8, count=20), fill=INK, width=.6, strands=1),
            part(oval(94, 67, 3.5, 8, count=20), fill=INK, width=.6, strands=1),
            part(oval(66, 64, 1.2, 2.2, count=12), fill=PAPER, color=None, width=0),
            part(oval(94, 64, 1.2, 2.2, count=12), fill=PAPER, color=None, width=0),
            part(oval(80, 87, 8, 6, start=0, end=math.pi, count=20), fill=None, width=1, strands=2)]


SHAPES = {
    'fire-emblem-three-houses': fire_emblem_shape,
    'fire-emblem-fortunes-weave': fire_emblem_fortunes_weave_shape,
    'zelda-botw': zelda_botw_shape,
    'zelda-totk': zelda_totk_shape,
    'mario-odyssey': mario_odyssey_shape,
    'mario-kart-8': mario_kart_shape,
    'smash-ultimate': smash_shape,
    'animal-crossing': animal_crossing_shape,
    'pokemon-sword-shield': pokemon_shape,
    'splatoon3': splatoon_shape,
    'xenoblade3': xenoblade_shape,
    'metroid-dread': metroid_shape,
    'kirby-forgotten-land': kirby_shape,
}

VIEWS = {
    'fire-emblem-three-houses': dict(angle=-6, sx=.94, sy=.94, shear=-.03),
    'fire-emblem-fortunes-weave': dict(angle=4, sx=.92, sy=.92, shear=.03),
    'zelda-botw': dict(angle=6, sx=.95, sy=.95),
    'zelda-totk': dict(angle=-4, sx=.94, sy=.88, shear=.03),
    'mario-odyssey': dict(angle=-6, sx=.96, sy=.92),
    'mario-kart-8': dict(angle=4, sx=.92, sy=.90),
    'smash-ultimate': dict(angle=-8, sx=.95, sy=.95),
    'animal-crossing': dict(angle=8, sx=.94, sy=.94),
    'pokemon-sword-shield': dict(angle=-5, sx=.92, sy=.92),
    'splatoon3': dict(angle=6, sx=.93, sy=.93),
    'xenoblade3': dict(angle=-7, sx=.94, sy=.94),
    'metroid-dread': dict(angle=5, sx=.95, sy=.90),
    'kirby-forgotten-land': dict(angle=-4, sx=.96, sy=.96),
}

ACCENTS = {
    'fire-emblem-three-houses': '#bd7b83', 'fire-emblem-fortunes-weave': '#c3928d',
    'zelda-botw': '#8ba87c', 'zelda-totk': '#66aaa2',
    'mario-odyssey': '#d98479', 'mario-kart-8': '#d6b657',
    'smash-ultimate': '#d4ae62', 'animal-crossing': '#84ad78',
    'pokemon-sword-shield': '#79a6c9', 'splatoon3': '#9b8dc1',
    'xenoblade3': '#bd827c', 'metroid-dread': '#d69662',
    'kirby-forgotten-land': '#df819e',
}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')


def main():
    briefs = {path.stem: json.loads(path.read_text())
              for path in (ROOT / 'data/briefs').glob('*.json')}
    assert set(briefs) == set(SHAPES)
    (ROOT / 'output').mkdir(parents=True, exist_ok=True)
    (ROOT / 'assets').mkdir(parents=True, exist_ok=True)
    order = list(SHAPES)
    items = [icon(slug, briefs[slug], transform(SHAPES[slug](), VIEWS[slug]), ACCENTS[slug])
             for slug in order]
    sheet, renderers = [], set()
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
    dump(ROOT / 'output' / 'switch-classics.excalidrawlib',
         dict(type='excalidrawlib', version=2, source='https://excalidraw.com', libraryItems=items))
    dump(ROOT / 'output' / 'icon-sheet.excalidraw', scene(sheet))
    sheet_svg = ROOT / 'assets' / 'icon-sheet.svg'
    sheet_svg.write_text(contact_sheet(items))
    for filename, width in [('icon-sheet.png', 1680), ('icon-sheet-small.png', 464)]:
        renderer = render_png(sheet_svg, ROOT / 'assets' / filename, width)
        if renderer:
            renderers.add(renderer)
    cards = ''.join(
        f'<article><a href="{slug}.excalidraw" download><img src="../assets/{slug}.svg" '
        f'alt="{html.escape(briefs[slug]["component"])} pencil icon"></a>'
        f'<a class="png" href="../assets/{slug}.png" download>PNG</a></article>'
        for slug in order)
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Nintendo Switch + Switch 2 game pencil icons</title><style>*{box-sizing:border-box}body{margin:0;background:#faf9f6;color:#292a28;font:16px/1.6 system-ui}main{max-width:1120px;margin:auto;padding:38px 26px}h1{font-size:30px;margin:6px 0}p{color:#686c66}a{color:#42664a}nav{display:flex;gap:22px;flex-wrap:wrap;margin:18px 0}.icons{display:grid;grid-template-columns:repeat(4,1fr);gap:22px;margin-top:28px}.icons article{margin:0;background:white;border-radius:4px}.icons img{display:block;width:100%}.png{display:block;text-align:center;font-size:12px;margin:-22px 0 10px;position:relative}@media(max-width:700px){.icons{grid-template-columns:repeat(2,1fr);gap:14px}}</style><main><small>13 NINTENDO SWITCH / SWITCH 2 GAMES</small><h1>Game pencil icons</h1><p>Simple symbolic objects, editable native lines and colored pencil hatching. Select an icon to download its Excalidraw scene.</p><nav><a href="switch-classics.excalidrawlib" download>Download Excalidraw library</a><a href="icon-sheet.excalidraw" download>Download editable sheet</a><a href="../assets/icon-sheet.png" download>Download PNG overview</a></nav><div class="icons">''' + cards + '</div><p>Unofficial symbolic interpretations, not box-art reproductions. Game names and original designs remain the property of their respective owners.</p></main></html>'
    (ROOT / 'output' / 'index.html').write_text(page)
    ids = [element['id'] for element in sheet]
    assert len(ids) == len(set(ids)) and len(items) == len(SHAPES)
    assert all(element['type'] in ('line', 'text') for element in sheet)
    assert all(math.isfinite(element[key]) for element in sheet
               for key in ('x', 'y', 'width', 'height'))
    assert all(element['width'] >= 0 and element['height'] >= 0 for element in sheet)
    for item in items:
        assert item['elements'][0]['points'] == [[0, 0], [160, 0], [160, 160], [0, 160], [0, 0]]
        assert all(element['groupIds'] == [item['id']] for element in item['elements'])
    links = re.findall(r'(?:href|src)="([^"]+)"', page)
    assert all((ROOT / 'output' / link).resolve().exists() for link in links)
    report = dict(items=len(items), totalElements=len(sheet),
                  elements={item['name']: len(item['elements']) for item in items},
                  previewLinks=len(links), embeddedImages=0, uniqueIds=True,
                  finiteGeometry=True, squareBase=True, grouping=True,
                  pngRenderers=sorted(renderers))
    dump(ROOT / 'data' / 'validation.json', report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
