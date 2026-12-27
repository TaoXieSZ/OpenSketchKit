"""Repository-wide structural checks: native libraries, README links, and private-file guards."""
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import zipfile
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
INTERNAL_HOST_FRAGMENTS = ('roblox' + '.atlassian.net', 'github' + '.rbx.com')
INTERNAL_HOST_MARKERS = [m.encode('utf-8') for m in INTERNAL_HOST_FRAGMENTS]
ZIP_CHUNK_BYTES = 4 * 1024 * 1024
ZIP_MAX_MEMBER_BYTES = 64 * 1024 * 1024
ZIP_MAX_NESTED_BYTES = 32 * 1024 * 1024
ZIP_MAX_DEPTH = 3


def git_files():
    raw = subprocess.check_output(['git', 'ls-files', '-z', '--cached'], cwd=ROOT)
    return sorted(p for p in raw.decode('utf-8').split('\0') if p)


def default_zip_budget():
    return {'bytes': 0, 'max_bytes': 600 * 1024 * 1024, 'members': 0, 'max_members': 20000}


def _scan_zip_stream(zf, budget, depth, label):
    for info in zf.infolist():
        if info.is_dir() or info.filename.endswith('/'):
            continue
        name = info.filename
        assert '\\' not in name, f'{label}: backslash not allowed in ZIP member path: {name!r}'
        pp = PurePosixPath(name)
        assert not pp.is_absolute() and '..' not in pp.parts, f'{label}: unsafe member path {name!r}'
        for part in pp.parts:
            assert part not in ('infra-icons', '.omr', '__pycache__'), f'{label}: forbidden member path {name!r}'
        assert not name.endswith(('.DS_Store', '.pyc')), f'{label}: junk member {name!r}'
        assert info.file_size <= ZIP_MAX_MEMBER_BYTES, f'{label}: ZIP member exceeds size cap: {name}'

        budget['members'] += 1
        assert budget['members'] <= budget['max_members'], f'{label}: ZIP member count budget exceeded'

        is_nested_zip = name.lower().endswith('.zip')
        if is_nested_zip:
            assert depth < ZIP_MAX_DEPTH, (
                f'{label}: nested ZIP exceeds max inspection depth {ZIP_MAX_DEPTH}: {name!r} (refusing uninspected archive)'
            )
            assert info.file_size <= ZIP_MAX_NESTED_BYTES, (
                f'{label}: nested ZIP exceeds in-memory size cap: {name!r}'
            )
        collect_nested = is_nested_zip
        nested_parts = [] if collect_nested else None
        member_bytes = 0
        try:
            with zf.open(info) as stream:
                carry = b''
                while True:
                    chunk = stream.read(ZIP_CHUNK_BYTES)
                    if not chunk:
                        break
                    member_bytes += len(chunk)
                    budget['bytes'] += len(chunk)
                    assert member_bytes <= ZIP_MAX_MEMBER_BYTES, f'{label}: member read exceeded cap {name}'
                    assert budget['bytes'] <= budget['max_bytes'], f'{label}: total uncompressed ZIP budget exceeded'
                    if nested_parts is not None:
                        nested_parts.append(chunk)
                    scan_buf = carry + chunk
                    assert not contains_internal_host(scan_buf), f'{label}: internal host reference inside ZIP member {name!r}'
                    carry = scan_buf[-64:]
        except zipfile.BadZipFile as exc:
            raise AssertionError(f'{label}: unreadable ZIP member {name!r}: {exc}') from exc

        if collect_nested and nested_parts is not None:
            inner_raw = b''.join(nested_parts)
            try:
                with zipfile.ZipFile(io.BytesIO(inner_raw)) as inner_zip:
                    _scan_zip_stream(inner_zip, budget, depth + 1, f'{label}!/{name}')
            except zipfile.BadZipFile as exc:
                raise AssertionError(f'{label}: invalid nested ZIP member {name!r}: {exc}') from exc


def contains_internal_host(data):
    lowered = data.lower()
    return any(marker in lowered for marker in INTERNAL_HOST_MARKERS)


def file_has_internal_host(path, chunk_bytes=ZIP_CHUNK_BYTES):
    carry = b''
    with open(path, 'rb') as stream:
        while True:
            chunk = stream.read(chunk_bytes)
            if not chunk:
                break
            scan_buf = carry + chunk
            if contains_internal_host(scan_buf):
                return True
            carry = scan_buf[-64:]
    return False


def scan_zip_file(zip_path):
    budget = default_zip_budget()
    try:
        with zipfile.ZipFile(zip_path) as zf:
            _scan_zip_stream(zf, budget, 0, str(zip_path))
    except zipfile.BadZipFile as exc:
        raise AssertionError(f'Invalid or corrupt tracked ZIP archive: {zip_path}: {exc}') from exc


def check_no_private_files(files):
    for f in files:
        parts = PurePosixPath(f).parts
        assert '\\' not in f, f'Backslash in tracked path not allowed: {f}'
        assert 'infra-icons' not in parts and '.omr' not in parts and '_site' not in parts, (
            f'Private or local build directory segment must not be tracked: {f}'
        )
        assert '__pycache__' not in parts and not f.endswith('.pyc') and not f.endswith('.DS_Store'), f'Junk file tracked: {f}'
    for f in files:
        p = ROOT / f
        if not p.is_file():
            continue
        if f.lower().endswith('.zip'):
            scan_zip_file(p)
            continue
        if f.lower().endswith(('.png', '.jpg', '.jpeg')):
            continue
        assert not file_has_internal_host(p), f'Internal host reference found in public file: {f}'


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
