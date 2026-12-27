"""Repository-wide structural checks: native libraries, README links, and private-file guards."""
import base64
import html
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
import zipfile
import zlib
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
INTERNAL_HOST_FRAGMENTS = ('roblox' + '.atlassian.net', 'github' + '.rbx.com')
INTERNAL_HOST_MARKERS = [m.encode('utf-8') for m in INTERNAL_HOST_FRAGMENTS]
ZIP_CHUNK_BYTES = 4 * 1024 * 1024
SCAN_CARRY_BYTES = 512
ZIP_MAX_MEMBER_BYTES = 64 * 1024 * 1024
ZIP_MAX_NESTED_BYTES = 32 * 1024 * 1024
ZIP_MAX_DEPTH = 3
PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
EXCALIDRAW_PNG_KEYWORD = 'application/vnd.excalidraw+json'
PNG_MAX_METADATA_BYTES = 64 * 1024 * 1024
PNG_MAX_SCENE_BYTES = 64 * 1024 * 1024
JSON_UNICODE_ESCAPE_RE = re.compile(rb'\\u([0-9a-fA-F]{4})')
PERCENT_ESCAPE_RE = re.compile(rb'%([0-9a-fA-F]{2})')
SVG_MAX_PAYLOAD_BLOCKS = 20
SVG_MAX_PAYLOAD_B64_BYTES = 32 * 1024 * 1024
SVG_MAX_SCENE_BYTES = 32 * 1024 * 1024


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
        is_png = name.lower().endswith('.png')
        is_svg = name.lower().endswith('.svg')
        collect_bytes = collect_nested or is_png or is_svg
        member_parts = [] if collect_bytes else None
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
                    if member_bytes == len(chunk) and chunk.startswith(PNG_SIGNATURE) and not collect_bytes:
                        is_png = True
                        collect_bytes = True
                        member_parts = []
                    if collect_bytes and member_parts is not None:
                        member_parts.append(chunk)
                    scan_buf = carry + chunk
                    assert not contains_internal_host(scan_buf), f'{label}: internal host reference inside ZIP member {name!r}'
                    carry = scan_buf[-SCAN_CARRY_BYTES:]
        except zipfile.BadZipFile as exc:
            raise AssertionError(f'{label}: unreadable ZIP member {name!r}: {exc}') from exc

        if is_png and member_parts is not None:
            member_raw = b''.join(member_parts)
            if member_raw.startswith(PNG_SIGNATURE):
                scan_png_bytes(member_raw, f'{label}!/{name}', budget=budget)

        if is_svg and member_parts is not None:
            scan_svg_bytes(b''.join(member_parts), f'{label}!/{name}', budget=budget)

        if is_nested_zip and member_parts is not None:
            inner_raw = b''.join(member_parts)
            try:
                with zipfile.ZipFile(io.BytesIO(inner_raw)) as inner_zip:
                    _scan_zip_stream(inner_zip, budget, depth + 1, f'{label}!/{name}')
            except zipfile.BadZipFile as exc:
                raise AssertionError(f'{label}: invalid nested ZIP member {name!r}: {exc}') from exc


def _unescape_ascii_match(m):
    code = int(m.group(1), 16)
    if code < 128:
        return chr(code).encode('ascii')
    return m.group(0)


def _unescape_pct_match(m):
    code = int(m.group(1), 16)
    return bytes([code]) if code < 128 else m.group(0)


def normalize_for_host_scan(data):
    unescaped = JSON_UNICODE_ESCAPE_RE.sub(_unescape_ascii_match, data)
    pct_decoded = PERCENT_ESCAPE_RE.sub(_unescape_pct_match, unescaped)
    return pct_decoded.replace(b'\\/', b'/')


def contains_internal_host(data):
    lowered = normalize_for_host_scan(data).lower()
    return any(marker in lowered for marker in INTERNAL_HOST_MARKERS)


def bounded_inflate(data, max_bytes, label, budget=None):
    try:
        d = zlib.decompressobj(zlib.MAX_WBITS)
        out = bytearray()
        view = data
        while view:
            limit = max_bytes - len(out)
            if budget is not None:
                limit = min(limit, budget['max_bytes'] - budget['bytes'])
            assert limit >= 0, f'{label}: decompression budget exhausted'
            chunk = d.decompress(view, limit + 1)
            out.extend(chunk)
            if budget is not None:
                budget['bytes'] += len(chunk)
            assert len(out) <= max_bytes, f'{label}: decompressed data exceeds size budget'
            if budget is not None:
                assert budget['bytes'] <= budget['max_bytes'], f'{label}: decompression exceeds shared budget'
            view = d.unconsumed_tail
        return bytes(out)
    except zlib.error as exc:
        raise AssertionError(f'{label}: invalid compressed metadata: {exc}') from exc


def _decode_scene_obj(obj, fallback_bytes, max_scene_bytes, label, budget=None):
    assert isinstance(obj, dict), f'{label}: scene metadata root must be an object'
    if 'encoded' in obj:
        assert obj.get('encoding') == 'bstring', f'{label}: unsupported scene encoding'
        bstr = obj['encoded']
        assert isinstance(bstr, str) and all(ord(c) <= 255 for c in bstr), f'{label}: invalid bstring in scene'
        raw = bstr.encode('latin1')
        if obj.get('compressed'):
            return bounded_inflate(raw, max_scene_bytes, f'{label} scene', budget=budget)
        if budget is not None:
            budget['bytes'] += len(raw)
            assert budget['bytes'] <= budget['max_bytes'], f'{label}: scene exceeds shared budget'
        return raw
    if budget is not None:
        budget['bytes'] += len(fallback_bytes)
        assert budget['bytes'] <= budget['max_bytes'], f'{label}: fallback scene exceeds shared budget'
    return fallback_bytes


def decode_excalidraw_png_scene(text_bytes, label, budget=None):
    try:
        obj = json.loads(text_bytes.decode('latin1'))
    except Exception as exc:
        raise AssertionError(f'{label}: invalid JSON in Excalidraw PNG tEXt metadata') from exc
    return _decode_scene_obj(obj, text_bytes, PNG_MAX_SCENE_BYTES, label, budget=budget)


def scan_png_bytes(png_bytes, label, budget=None):
    assert png_bytes.startswith(PNG_SIGNATURE), f'{label}: invalid PNG signature'
    assert not contains_internal_host(png_bytes), f'{label}: internal host string in PNG raw bytes'
    if budget is None:
        budget = {'bytes': 0, 'max_bytes': PNG_MAX_METADATA_BYTES}
    offset = len(PNG_SIGNATURE)
    saw_iend = False
    while offset < len(png_bytes):
        assert offset + 12 <= len(png_bytes), f'{label}: truncated PNG chunk header'
        length = struct.unpack('>I', png_bytes[offset:offset + 4])[0]
        ctype = png_bytes[offset + 4:offset + 8]
        assert length <= 32 * 1024 * 1024 and offset + 12 + length <= len(png_bytes), (
            f'{label}: PNG chunk length out of bounds'
        )
        data = png_bytes[offset + 8:offset + 8 + length]
        offset += 12 + length
        if ctype == b'tEXt':
            keyword, sep, text = data.partition(b'\x00')
            assert sep, f'{label}: malformed PNG tEXt chunk'
            if keyword.decode('latin1') == EXCALIDRAW_PNG_KEYWORD:
                scene_bytes = decode_excalidraw_png_scene(text, label, budget=budget)
                assert not contains_internal_host(scene_bytes), (
                    f'{label}: internal host reference in embedded Excalidraw scene'
                )
            else:
                budget['bytes'] += len(text)
                assert budget['bytes'] <= budget['max_bytes'], f'{label}: PNG decompressed metadata budget exceeded'
            assert not contains_internal_host(text), f'{label}: internal host string in PNG tEXt chunk'
        elif ctype == b'zTXt':
            keyword, sep, rest = data.partition(b'\x00')
            assert sep and rest[:1] == b'\x00', f'{label}: unsupported PNG zTXt method'
            plain = bounded_inflate(rest[1:], budget['max_bytes'], f'{label} zTXt', budget=budget)
            assert not contains_internal_host(plain), f'{label}: internal host string in PNG zTXt chunk'
        elif ctype == b'iTXt':
            keyword, sep, rest = data.partition(b'\x00')
            assert sep and len(rest) >= 2, f'{label}: malformed PNG iTXt header'
            comp_flag = rest[0]
            after_comp = rest[2:]
            _, sep2, after_lang = after_comp.partition(b'\x00')
            _, sep3, text_part = after_lang.partition(b'\x00')
            assert sep2 and sep3, f'{label}: malformed PNG iTXt fields'
            if comp_flag == 1:
                plain = bounded_inflate(text_part, budget['max_bytes'], f'{label} iTXt', budget=budget)
            else:
                budget['bytes'] += len(text_part)
                assert budget['bytes'] <= budget['max_bytes'], f'{label}: PNG decompressed metadata budget exceeded'
                plain = text_part
            assert not contains_internal_host(plain), f'{label}: internal host string in PNG iTXt chunk'
        if ctype == b'IEND':
            saw_iend = True
            tail = png_bytes[offset:offset + 16 * 1024 * 1024]
            assert not contains_internal_host(tail), f'{label}: internal host string in PNG trailing data'
            break
    assert saw_iend, f'{label}: PNG missing IEND chunk'


def scan_png_file(path):
    p = Path(path)
    assert p.stat().st_size <= 64 * 1024 * 1024, f'{p}: PNG file exceeds size cap'
    scan_png_bytes(p.read_bytes(), str(p))


def scan_svg_bytes(svg_bytes, label, budget=None):
    assert not contains_internal_host(svg_bytes), f'{label}: internal host string in SVG text'
    if budget is None:
        budget = {'bytes': 0, 'max_bytes': 64 * 1024 * 1024}
    xml_decoded = html.unescape(svg_bytes.decode('utf-8', errors='replace')).encode('utf-8', errors='ignore')
    assert not contains_internal_host(xml_decoded), (
        f'{label}: internal host reference after XML entity decoding in SVG text or attributes'
    )
    start_marker = b'<!-- payload-start -->'
    end_marker = b'<!-- payload-end -->'
    pos = 0
    blocks = 0
    while True:
        s = svg_bytes.find(start_marker, pos)
        if s == -1:
            break
        e = svg_bytes.find(end_marker, s + len(start_marker))
        assert e != -1, f'{label}: unterminated SVG payload block'
        blocks += 1
        assert blocks <= SVG_MAX_PAYLOAD_BLOCKS, f'{label}: too many SVG payload blocks'
        seg = b''.join(svg_bytes[s + len(start_marker):e].split())
        pos = e + len(end_marker)
        assert len(seg) <= SVG_MAX_PAYLOAD_B64_BYTES, f'{label}: SVG payload base64 exceeds size cap'
        if not seg:
            raise AssertionError(f'{label}: empty SVG embedded scene payload cannot be inspected')
        try:
            raw_json = base64.b64decode(seg, validate=True)
        except Exception as exc:
            raise AssertionError(f'{label}: invalid base64 in SVG embedded scene') from exc
        obj = None
        for enc in ('utf-8', 'latin1'):
            try:
                obj = json.loads(raw_json.decode(enc))
                break
            except (UnicodeDecodeError, ValueError):
                continue
        assert isinstance(obj, dict), f'{label}: SVG embedded scene JSON must decode to an object'
        scene_bytes = _decode_scene_obj(obj, raw_json, SVG_MAX_SCENE_BYTES, label, budget=budget)
        assert not contains_internal_host(scene_bytes), f'{label}: internal host reference in embedded SVG scene'
    if b'payload-type:' in svg_bytes and blocks == 0:
        raise AssertionError(f'{label}: SVG declares payload-type but has no inspectable payload block')


def scan_svg_file(path):
    p = Path(path)
    assert p.stat().st_size <= ZIP_MAX_MEMBER_BYTES, f'{p}: SVG file exceeds size cap'
    scan_svg_bytes(p.read_bytes(), str(p))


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
            carry = scan_buf[-SCAN_CARRY_BYTES:]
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
        if f.lower().endswith('.svg'):
            scan_svg_file(p)
            continue
        with open(p, 'rb') as fh:
            magic = fh.read(len(PNG_SIGNATURE))
        if magic == PNG_SIGNATURE:
            scan_png_file(p)
        else:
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
