"""Repository-wide structural checks: native libraries, README links, and private-file guards."""
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_PREFIXES = ('infra-icons/', '.omr/', '_site/')
INTERNAL_HOST_FRAGMENTS = ('roblox' + '.atlassian.net', 'github' + '.rbx.com')


def git_files():
    raw = subprocess.check_output(['git', 'ls-files', '-z', '--cached'], cwd=ROOT)
    return sorted(p for p in raw.decode('utf-8').split('\0') if p)


def check_no_private_files(files):
    for f in files:
        assert not f.startswith(FORBIDDEN_PREFIXES), f'Private/local path must not be tracked: {f}'
        assert '__pycache__' not in f and not f.endswith('.pyc') and not f.endswith('.DS_Store'), f'Junk file tracked: {f}'
    markers = [m.encode('utf-8') for m in INTERNAL_HOST_FRAGMENTS]
    for f in files:
        if f.endswith(('.zip', '.png', '.jpg', '.jpeg')):
            continue
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 80 * 1024 * 1024:
            continue
        raw = p.read_bytes()
        for marker in markers:
            assert marker not in raw, f'Internal host reference found in public file: {f}'


def check_libraries(files):
    libs = [f for f in files if f.endswith('.excalidrawlib')]
    for f in libs:
        data = json.loads((ROOT / f).read_text(encoding='utf-8'))
        assert data.get('type') == 'excalidrawlib' and data.get('version') == 2, f'Bad library header: {f}'
        items = data.get('libraryItems')
        assert isinstance(items, list) and items, f'Empty libraryItems: {f}'
        item_ids = [i['id'] for i in items]
        assert len(item_ids) == len(set(item_ids)), f'Duplicate item ids in {f}'
        for it in items:
            assert isinstance(it.get('name'), str) and it['name'], f'Item missing name in {f}'
            els = it.get('elements')
            assert isinstance(els, list) and els, f'Item has no elements in {f}'
            eids = [e['id'] for e in els]
            assert len(eids) == len(set(eids)), f'Duplicate element ids in {f} ({it["name"]})'
            for e in els:
                assert e.get('type') != 'image', f'Embedded raster image in native library: {f}'
                for k in ('width', 'height'):
                    if k in e:
                        assert isinstance(e[k], (int, float)) and math.isfinite(e[k]) and e[k] >= 0, f'Invalid {k} in {f}'
    return len(libs)


def check_readme_links(files):
    mds = [f for f in files if f.endswith('README.md') or f == 'README.md']
    link_re = re.compile(r'\]\(([^)]+)\)')
    checked = 0
    for md in mds:
        base = (ROOT / md).parent
        text = (ROOT / md).read_text(encoding='utf-8')
        for raw in link_re.findall(text):
            target = raw.strip()
            if target.startswith('<') and '>' in target:
                target = target[1:target.index('>')]
            elif ' ' in target:
                target = target.split(' ')[0]
            if target.startswith(('http://', 'https://', 'mailto:', '#')):
                continue
            clean = unquote(target.split('#')[0])
            if not clean:
                continue
            p = (base / clean).resolve()
            assert p.exists(), f'Broken relative link in {md}: {target}'
            checked += 1
    return len(mds), checked


def check_catalog_sync(files):
    cat = ROOT / 'catalog' / 'icons.json'
    bundled = ROOT / 'skills' / 'handdraw-tech-icons' / 'data' / 'icon-index.json'
    if cat.is_file() or bundled.is_file():
        assert cat.is_file() and bundled.is_file(), 'Both catalog/icons.json and bundled skill icon-index.json must exist'
        assert cat.read_bytes() == bundled.read_bytes(), (
            'Bundled skill icon-index.json differs from catalog/icons.json; '
            'copy catalog/icons.json to skills/handdraw-tech-icons/data/icon-index.json and re-run skills/scripts/package_skill.py'
        )


def check_license_copies():
    for name in ('LICENSE', 'NOTICE.md'):
        root_doc = ROOT / name
        skill_doc = ROOT / 'skills' / 'handdraw-tech-icons' / name
        assert root_doc.is_file() and skill_doc.is_file(), f'{name} must exist at repo root and in bundled skill dir'
        assert root_doc.read_bytes() == skill_doc.read_bytes(), (
            f'skills/handdraw-tech-icons/{name} differs from root {name}; copy root {name} into the skill dir and re-run skills/scripts/package_skill.py'
        )


def main():
    files = git_files()
    check_no_private_files(files)
    libs = check_libraries(files)
    md_count, link_count = check_readme_links(files)
    check_catalog_sync(files)
    check_license_copies()
    out = {
        'status': 'passed',
        'tracked_files': len(files),
        'excalidrawlib_checked': libs,
        'readme_files_checked': md_count,
        'relative_links_checked': link_count,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'REPO VERIFY FAILED: {exc}', file=sys.stderr)
        raise
