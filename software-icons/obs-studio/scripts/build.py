"""Build the editable OBS Studio pencil icon."""
import json
import math
from pathlib import Path

from pencil import METAL, PAPER, bezier, icon, oval, part, render_png, scene, svg, transform

ROOT = Path(__file__).resolve().parents[1]


def rotate(points, degrees):
    angle = math.radians(degrees)
    cosine, sine = math.cos(angle), math.sin(angle)
    return [(80 + (x - 80) * cosine - (y - 80) * sine,
             80 + (x - 80) * sine + (y - 80) * cosine) for x, y in points]


def blade():
    points = (bezier((80, 72), (66, 52), (69, 32), (80, 25))
              + oval(80, 80, 55, start=-math.pi / 2, end=math.pi / 6, count=30)
              + bezier((127.63, 107.5), (110, 85), (98, 70), (80, 72)))
    points.append(points[0])
    return points


def obs_shape():
    parts = [part(oval(80, 80, 55, count=72), fill=PAPER, width=1.15)]
    parts += [part(rotate(blade(), angle), fill=METAL, width=1.2, strands=3)
              for angle in (0, 120, 240)]
    parts.append(part(oval(80, 80, 55, count=72), fill=None, width=1.05, strands=2))
    return parts


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')


def main():
    brief = json.loads((ROOT / 'data/brief.json').read_text())
    parts = transform(obs_shape(), dict(angle=-5, sx=.96, sy=.96))
    item = icon('obs-studio', brief, parts, '#7d89b1')
    assert len(parts) == 5
    (ROOT / 'output').mkdir(parents=True, exist_ok=True)
    (ROOT / 'assets').mkdir(parents=True, exist_ok=True)
    dump(ROOT / 'output/obs-studio.excalidraw', scene(item['elements']))
    dump(ROOT / 'output/obs-studio.excalidrawlib',
         dict(type='excalidrawlib', version=2, source='https://excalidraw.com', libraryItems=[item]))
    svg_path = ROOT / 'assets/obs-studio.svg'
    svg_path.write_text(svg(item['elements']))
    renderer = render_png(svg_path, ROOT / 'assets/obs-studio.png', 512)
    ids = [element['id'] for element in item['elements']]
    assert len(ids) == len(set(ids))
    assert all(element['type'] in ('line', 'text') for element in item['elements'])
    assert all(math.isfinite(element[key]) for element in item['elements']
               for key in ('x', 'y', 'width', 'height'))
    assert all(element['groupIds'] == [item['id']] for element in item['elements'])
    (ROOT / 'output/index.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OBS Studio pencil icon</title><style>body{margin:0;background:#faf9f6;color:#292a28;font:16px/1.6 system-ui}main{max-width:620px;margin:auto;padding:36px 24px;text-align:center}img{width:100%;max-width:512px}a{color:#42664a}nav{display:flex;justify-content:center;gap:20px;flex-wrap:wrap}</style><main><h1>OBS Studio</h1><p>Three curved blades, native editable lines and indigo pencil hatching.</p><nav><a href="obs-studio.excalidrawlib" download>Download library</a><a href="obs-studio.excalidraw" download>Download scene</a><a href="../assets/obs-studio.png" download>PNG</a></nav><img src="../assets/obs-studio.svg" alt="OBS Studio pencil icon"><p>Unofficial hand-drawn adaptation. OBS Studio and its logo remain the property of their respective owners.</p></main></html>''')
    report = dict(items=1, blades=3, totalElements=len(item['elements']),
                  embeddedImages=0, uniqueIds=True, finiteGeometry=True,
                  grouping=True, pngRenderer=renderer)
    dump(ROOT / 'data/validation.json', report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
