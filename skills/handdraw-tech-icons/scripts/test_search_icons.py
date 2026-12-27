"""Unit and offline integration tests for icon_store.py and search_icons.py (stdlib only)."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS.parent
REPO_ROOT = SCRIPTS.parents[2]
sys.path.insert(0, str(SCRIPTS))

import icon_store
import search_icons


def sample_elements(group='g1', prefix='e'):
    return [
        {
            'id': f'{prefix}-1', 'type': 'line', 'x': 10, 'y': 20, 'width': 40, 'height': 30,
            'points': [[0, 0], [40, 30]], 'groupIds': [group], 'strokeColor': '#222222',
            'backgroundColor': 'transparent', 'strokeWidth': 2,
        },
        {
            'id': f'{prefix}-2', 'type': 'text', 'x': 15, 'y': 55, 'width': 30, 'height': 14,
            'originalText': 'CVM', 'text': 'CVM', 'groupIds': [group], 'strokeColor': '#222222',
        },
    ]


def synthetic_index():
    return {
        'schemaVersion': 1,
        'items': [
            {
                'id': 'pencil-v2-tke', 'name': 'TKE', 'title': 'TKE — Kubernetes Engine',
                'aliases': ['Tencent Kubernetes Engine', 'Kubernetes', '容器服务'],
                'collection': 'tencent-pencil-v2', 'style': 'pencil-v2', 'category': 'compute-container',
                'variant': 'default', 'tags': [], 'preview': 'a.svg', 'library': 'a.excalidrawlib',
                'itemId': 'pencil-v2-tke', 'sourceNote': 'n', 'sourceUrl': '',
                'search': 'tke tke — kubernetes engine tencent kubernetes engine kubernetes 容器服务',
            },
            {
                'id': 'tc-all:tke:blue', 'name': '容器服务', 'title': '容器服务',
                'aliases': ['TKE'], 'collection': 'tencent-cloud-all', 'style': 'tencent-outline',
                'category': 'compute-container', 'variant': 'blue', 'tags': [],
                'preview': 'b.svg', 'library': 'b.excalidrawlib', 'itemId': 'tc-tke-blue',
                'sourceNote': 'n', 'sourceUrl': '',
                'search': '容器服务 容器服务 tke compute-container',
            },
            {
                'id': 'tc-all:tke:mono', 'name': '容器服务', 'title': '容器服务',
                'aliases': ['TKE'], 'collection': 'tencent-cloud-all', 'style': 'tencent-outline',
                'category': 'compute-container', 'variant': 'mono', 'tags': [],
                'preview': 'c.svg', 'library': 'c.excalidrawlib', 'itemId': 'tc-tke-mono',
                'sourceNote': 'n', 'sourceUrl': '',
                'search': '容器服务 容器服务 tke compute-container',
            },
        ],
    }


class PureLogicTests(unittest.TestCase):
    def test_default_hides_mono_duplicates(self):
        ranked, total = search_icons.search_items(synthetic_index(), 'tke')
        self.assertEqual(total, 2)
        self.assertTrue(all(e['variant'] != 'mono' for e, _ in ranked))
        self.assertEqual(ranked[0][0]['id'], 'pencil-v2-tke')

    def test_mono_variant_filter(self):
        ranked, total = search_icons.search_items(synthetic_index(), 'tke', variant='mono')
        self.assertEqual(total, 1)
        self.assertEqual(ranked[0][0]['variant'], 'mono')

    def test_split_terms(self):
        self.assertEqual(search_icons.split_terms('tke redis mysql'), ['tke', 'redis', 'mysql'])
        self.assertEqual(search_icons.split_terms('云数据库 Redis, 对象存储'), ['云数据库 Redis', '对象存储'])
        self.assertEqual(search_icons.split_terms('tke、redis'), ['tke', 'redis'])

    def test_clone_elements_unique_ids_and_rebase(self):
        els = sample_elements()
        c1 = icon_store.clone_elements(els)
        c2 = icon_store.clone_elements(els)
        self.assertEqual(els[0]['id'], 'e-1')
        all_ids = [e['id'] for e in c1 + c2]
        self.assertEqual(len(all_ids), len(set(all_ids)))
        self.assertNotEqual(c1[0]['groupIds'][0], c2[0]['groupIds'][0])
        self.assertEqual(c1[0]['groupIds'], c1[1]['groupIds'])
        x0, y0, _, _ = icon_store.elements_bbox(c1)
        self.assertAlmostEqual(x0, 0, places=3)
        self.assertAlmostEqual(y0, 0, places=3)

    def test_clone_without_labels(self):
        c = icon_store.clone_elements(sample_elements(), include_label=False)
        self.assertTrue(all(e['type'] != 'text' for e in c))

    def test_shared_used_ids_across_groups(self):
        used = set()
        c1 = icon_store.clone_elements(sample_elements(), used_ids=used)
        c2 = icon_store.clone_elements(sample_elements(), used_ids=used)
        ids = [e['id'] for e in c1 + c2]
        self.assertEqual(len(ids), len(set(ids)))

    def test_normalize_group_scales_lines_and_text(self):
        els = sample_elements()
        els.append({
            'id': 'e-3', 'type': 'line', 'x': 30, 'y': 30, 'width': 10, 'height': 50,
            'points': [[-5, -10], [5, 40]], 'groupIds': ['g1'],
        })
        cloned = icon_store.clone_elements(els)
        bx0, by0, bx1, by1 = icon_store.elements_bbox(cloned)
        factor = 100.0 / max(bx1 - bx0, by1 - by0)
        icon_store.normalize_group(cloned, 100.0)
        x0, y0, x1, y1 = icon_store.elements_bbox(cloned)
        self.assertAlmostEqual(max(x1 - x0, y1 - y0), 100.0, places=2)
        for e in cloned:
            if e['type'] == 'line':
                xs = [e['x'] + p[0] for p in e['points']]
                self.assertAlmostEqual(max(xs) - min(xs), e['width'], places=3)
            if e['type'] == 'text':
                self.assertAlmostEqual(e['fontSize'], round(16 * factor, 2), places=2)

    def test_layout_and_library_shapes(self):
        groups = [icon_store.clone_elements(sample_elements(prefix=f'g{i}')) for i in range(3)]
        flat = icon_store.layout_grid(groups, cols=2, cell_width=200, cell_height=200)
        self.assertEqual(len(flat), 6)
        self.assertEqual(len({e['id'] for e in flat}), 6)
        lib = icon_store.make_library([{'name': 'A', 'elements': groups[0]}, {'name': 'A', 'elements': groups[0]}])
        self.assertEqual(lib['type'], 'excalidrawlib')
        self.assertEqual(len(lib['libraryItems']), 2)
        lib_ids = [e['id'] for i in lib['libraryItems'] for e in i['elements']]
        self.assertEqual(len(lib_ids), len(set(lib_ids)))
        self.assertNotEqual(lib['libraryItems'][0]['id'], lib['libraryItems'][1]['id'])


def _load_real_index_or_skip():
    candidates = [
        SKILL_DIR / 'data' / 'icon-index.json',
        REPO_ROOT / 'catalog' / 'icons.json',
    ]
    for p in candidates:
        if p.is_file():
            return json.loads(p.read_text(encoding='utf-8'))
    return None


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = _load_real_index_or_skip()
        cls.has_local_libs = (REPO_ROOT / 'tencent-cloud/pencil-icons-v2/Tencent-Cloud-Pencil-V2.excalidrawlib').is_file()
        if (os.environ.get('OSK_REQUIRE_INTEGRATION') == '1'
                and (cls.index is None or not cls.has_local_libs)):
            raise AssertionError('OSK_REQUIRE_INTEGRATION=1 但缺少 icon-index.json 或本地素材库文件')

    def run_cli(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = search_icons.main(argv)
        return code, json.loads(buf.getvalue())

    def test_real_search_tke_and_compose(self):
        if self.index is None or not self.has_local_libs:
            self.skipTest('catalog/icons.json or local libraries not present yet')
        code, out = self.run_cli(['tke', '--limit', '5'])
        self.assertEqual(code, 0)
        self.assertGreater(out['returned'], 0)

        with tempfile.TemporaryDirectory() as tmp:
            scene_path = Path(tmp) / 'nested' / 'arch.excalidraw'
            code, out = self.run_cli([
                'tke redis mysql', '--compose', str(scene_path), '--cols', '3',
                '--repo-root', str(REPO_ROOT),
            ])
            self.assertEqual(code, 0, out)
            self.assertEqual(out['unmatched'], [])
            data = json.loads(scene_path.read_text(encoding='utf-8'))
            self.assertEqual(data['type'], 'excalidraw')
            ids = [e['id'] for e in data['elements']]
            self.assertEqual(len(ids), len(set(ids)))

            lib_path = Path(tmp) / 'pack.excalidrawlib'
            code, out = self.run_cli([
                '--ids', 'pencil-v2-tke,software-obs-studio',
                '--export-lib', str(lib_path), '--repo-root', str(REPO_ROOT),
            ])
            self.assertEqual(code, 0, out)
            lib = json.loads(lib_path.read_text(encoding='utf-8'))
            self.assertEqual(len(lib['libraryItems']), 2)
            lib_eids = [e['id'] for i in lib['libraryItems'] for e in i['elements']]
            self.assertEqual(len(lib_eids), len(set(lib_eids)))

    def test_unmatched_and_strict(self):
        if self.index is None or not self.has_local_libs:
            self.skipTest('catalog/icons.json or local libraries not present yet')
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / 'none.excalidraw'
            code, out = self.run_cli(['zzz-no-such-icon-zzz', '--compose', str(p1), '--repo-root', str(REPO_ROOT)])
            self.assertEqual(code, 1)
            self.assertFalse(p1.exists())

            p2 = Path(tmp) / 'strict.excalidraw'
            code, out = self.run_cli(['tke zzz-no-such-icon-zzz', '--compose', str(p2), '--strict', '--repo-root', str(REPO_ROOT)])
            self.assertEqual(code, 2)
            self.assertFalse(p2.exists())

            p3 = Path(tmp) / 'partial.excalidraw'
            code, out = self.run_cli(['tke zzz-no-such-icon-zzz', '--compose', str(p3), '--repo-root', str(REPO_ROOT)])
            self.assertEqual(code, 0)
            self.assertEqual(out['unmatched'], ['zzz-no-such-icon-zzz'])
            self.assertTrue(p3.is_file())

    def test_isolated_install_outside_repo(self):
        if self.index is None or not self.has_local_libs:
            self.skipTest('catalog/icons.json or local libraries not present yet')
        with tempfile.TemporaryDirectory() as tmp:
            home = (Path(tmp) / 'home').resolve()
            home.mkdir()
            (home / '.claude').mkdir()
            env = dict(os.environ)
            env.pop('CODEX_HOME', None)
            r = subprocess.run(
                [sys.executable, '-B', str(SKILL_DIR / 'scripts' / 'install.py'), '--home', str(home)],
                capture_output=True, text=True, env=env, cwd=tmp,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            installed_script = home / '.agents/skills/handdraw-tech-icons/scripts/search_icons.py'
            self.assertTrue(installed_script.is_file())
            self.assertIn(home, installed_script.resolve().parents)

            run_env = dict(env)
            run_env['OPENSKETCHKIT_HOME'] = str(REPO_ROOT)
            run_env['OPENSKETCHKIT_CACHE'] = str(Path(tmp) / 'cache')
            out_scene = Path(tmp) / 'installed-scene.excalidraw'
            r2 = subprocess.run(
                [sys.executable, '-B', str(installed_script), 'tke redis', '--compose', str(out_scene), '--repo-root', str(REPO_ROOT)],
                capture_output=True, text=True, cwd=tmp, env=run_env,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            summary = json.loads(r2.stdout)
            self.assertEqual(summary['matched'], 2)
            self.assertTrue(out_scene.is_file())

            r3 = subprocess.run(
                [sys.executable, '-B', str(installed_script), 'obs', '--limit', '3'],
                capture_output=True, text=True, cwd=tmp, env=run_env,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertGreater(json.loads(r3.stdout)['returned'], 0)

    def test_facet_only_compose_not_truncated_and_ids(self):
        if self.index is None or not self.has_local_libs:
            self.skipTest('catalog/icons.json or local libraries not present yet')
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / 'v2-all.excalidraw'
            code, out = self.run_cli([
                '', '--collection', 'tencent-pencil-v2', '--compose', str(out_path), '--cols', '5',
                '--repo-root', str(REPO_ROOT),
            ])
            self.assertEqual(code, 0, out)
            self.assertEqual(out['unmatched'], [])
            self.assertEqual(out['matched'], 20)
            scene = json.loads(out_path.read_text(encoding='utf-8'))
            self.assertGreater(len(scene['elements']), 20 * 5)

            ids_path = Path(tmp) / 'by-ids.excalidraw'
            code, out = self.run_cli([
                '--ids', 'pencil-v2-redis,pencil-v2-tke', '--compose', str(ids_path), '--repo-root', str(REPO_ROOT),
            ])
            self.assertEqual(code, 0, out)
            self.assertEqual([x['id'] for x in out['compose']['items']], ['pencil-v2-redis', 'pencil-v2-tke'])

            code, out = self.run_cli(['--ids', 'pencil-v2-tke,does-not-exist-999'])
            self.assertEqual(code, 0)
            self.assertEqual(out['unmatched'], ['does-not-exist-999'])
            self.assertEqual(out['returned'], 1)


class RobustnessTests(unittest.TestCase):
    def test_rel_path_guard(self):
        for bad in ('../x.excalidrawlib', 'a/../../x.excalidrawlib', '/abs/x.excalidrawlib',
                    'a\\b.excalidrawlib', 'C:/x.excalidrawlib', 'a.svg', ''):
            with self.assertRaises(ValueError, msg=bad):
                icon_store._validate_rel_path(bad, '.excalidrawlib')
        icon_store._validate_rel_path('a/b/c.excalidrawlib', '.excalidrawlib')

    def test_load_library_remote_cache_offline(self):
        from unittest import mock
        fake_lib = {
            'type': 'excalidrawlib', 'version': 2,
            'libraryItems': [{'id': 'x1', 'name': 'X', 'elements': sample_elements()}],
        }
        raw_bytes = json.dumps(fake_lib).encode('utf-8')
        calls = []

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return raw_bytes

        def fake_open(req, timeout=None):
            calls.append(getattr(req, 'full_url', str(req)))
            return FakeResp()

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(icon_store, 'find_repo_root', return_value=None):
                with mock.patch.object(icon_store.urllib.request, 'urlopen', side_effect=fake_open):
                    d1, _ = icon_store.load_library('some/pkg.excalidrawlib', cache_dir=tmp)
                    self.assertEqual(d1['libraryItems'][0]['id'], 'x1')
                    self.assertEqual(len(calls), 1)

                    d2, _ = icon_store.load_library('some/pkg.excalidrawlib', cache_dir=tmp)
                    self.assertEqual(d2, d1)
                    self.assertEqual(len(calls), 1, 'second load must hit cache without network')

                    cached_files = list(Path(tmp).rglob('*.excalidrawlib'))
                    self.assertEqual(len(cached_files), 1)
                    cached_files[0].write_bytes(b'corrupt json')
                    d3, _ = icon_store.load_library('some/pkg.excalidrawlib', cache_dir=tmp)
                    self.assertEqual(d3, d1)
                    self.assertEqual(len(calls), 2, 'corrupt cache must refetch and repair')
                    self.assertEqual(list(Path(tmp).rglob('*.tmp')), [], 'no leftover temp files')

                with mock.patch.object(icon_store.urllib.request, 'urlopen', side_effect=OSError('offline')):
                    with self.assertRaises(RuntimeError):
                        icon_store.load_library('other/pkg.excalidrawlib', cache_dir=str(Path(tmp) / 'empty'))

    def test_non_object_json_cache_recovers_via_network_even_with_force_refresh(self):
        from unittest import mock
        fake_lib = {
            'type': 'excalidrawlib', 'version': 2,
            'libraryItems': [{'id': 'ok1', 'name': 'OK', 'elements': sample_elements()}],
        }
        raw_bytes = json.dumps(fake_lib).encode('utf-8')

        class FakeResp:
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return raw_bytes

        for bad_payload in (b'[]', b'"string-root"', b'123'):
            with tempfile.TemporaryDirectory() as tmp:
                entry = {'library': 'pkg/lib.excalidrawlib', 'itemId': 'ok1', 'title': 'OK'}
                with mock.patch.object(icon_store, 'find_repo_root', return_value=None):
                    with mock.patch.object(icon_store.urllib.request, 'urlopen', return_value=FakeResp()) as m_get:
                        icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                        cache_files = [p for p in Path(tmp).rglob('*.excalidrawlib')]
                        self.assertEqual(len(cache_files), 1)
                        for force in (False, True):
                            cache_files[0].write_bytes(bad_payload)
                            m_get.reset_mock()
                            got = icon_store.get_library_item(entry, cache_dir=tmp, force_refresh=force)
                            self.assertEqual(got['id'], 'ok1')
                            self.assertEqual(m_get.call_count, 1)

    def test_cache_ttl_etag_304_and_offline_fallback(self):
        import urllib.error
        from unittest import mock
        fake_lib = {
            'type': 'excalidrawlib', 'version': 2,
            'libraryItems': [{'id': 'x1', 'name': 'X', 'elements': sample_elements()}],
        }
        raw_bytes = json.dumps(fake_lib).encode('utf-8')

        class FakeResp:
            headers = {'ETag': '"etag-v1"'}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return raw_bytes

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(icon_store, 'find_repo_root', return_value=None):
                with mock.patch.dict(os.environ, {'OPENSKETCHKIT_CACHE_TTL': '0'}):
                    with mock.patch.object(icon_store.urllib.request, 'urlopen', return_value=FakeResp()) as m200:
                        icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                        self.assertEqual(m200.call_count, 1)

                    saw_304 = []

                    def raise_304(req, timeout=None):
                        inm = [v for k, v in req.headers.items() if k.lower() == 'if-none-match']
                        self.assertEqual(inm, ['"etag-v1"'])
                        saw_304.append(1)
                        raise urllib.error.HTTPError(req.full_url, 304, 'Not Modified', hdrs=None, fp=None)

                    with mock.patch.object(icon_store.urllib.request, 'urlopen', side_effect=raise_304):
                        d304, _ = icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                        self.assertEqual(d304, fake_lib)
                        self.assertEqual(saw_304, [1])

                    with mock.patch.object(icon_store.urllib.request, 'urlopen', side_effect=OSError('offline')):
                        doff, _ = icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                        self.assertEqual(doff, fake_lib)

    def test_mismatched_cache_meta_digest_forces_unconditional_get(self):
        import urllib.error
        from unittest import mock
        lib_v1 = {'type': 'excalidrawlib', 'version': 2, 'libraryItems': [{'id': 'v1-item', 'name': 'V1', 'elements': sample_elements()}]}
        lib_v2 = {'type': 'excalidrawlib', 'version': 2, 'libraryItems': [{'id': 'v2-item', 'name': 'V2', 'elements': sample_elements()}]}
        raw_v1 = json.dumps(lib_v1).encode('utf-8')
        raw_v2 = json.dumps(lib_v2).encode('utf-8')

        class Resp:
            headers = {'ETag': '"etag-v2"'}

            def __init__(self, payload):
                self._payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return self._payload

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(icon_store, 'find_repo_root', return_value=None):
                with mock.patch.object(icon_store.urllib.request, 'urlopen', return_value=Resp(raw_v1)):
                    icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                cache_file = next(Path(tmp).rglob('*.excalidrawlib'))

                # Simulate interleaved writer overwriting content without updating meta (old ETag pairing)
                cache_file.write_bytes(raw_v2)

                def fake_server(req, timeout=None):
                    # Server would reply 304 to old ETag, and full 200 only when no If-None-Match is sent
                    if any(k.lower() == 'if-none-match' for k in req.headers):
                        raise urllib.error.HTTPError(req.full_url, 304, 'Not Modified', hdrs=None, fp=None)
                    return Resp(raw_v2)

                with mock.patch.dict(os.environ, {'OPENSKETCHKIT_CACHE_TTL': '0'}):
                    with mock.patch.object(icon_store.urllib.request, 'urlopen', side_effect=fake_server):
                        got, _ = icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp, force_refresh=True)
                        self.assertEqual(got, lib_v2)
                        cache_file.write_bytes(json.dumps(lib_v1).encode('utf-8'))
                        got2, _ = icon_store.load_library('pkg/lib.excalidrawlib', cache_dir=tmp)
                        self.assertEqual(got2, lib_v2, 'digest mismatch must skip If-None-Match and fetch full content')

    def test_non_finite_size_rejected_and_no_invalid_json_written(self):
        for bad_size in ('nan', 'inf', '-inf', '-5'):
            with self.assertRaises(ValueError):
                icon_store.normalize_group(sample_elements(), float(bad_size))
            with tempfile.TemporaryDirectory() as tmp:
                out_path = Path(tmp) / 'bad.excalidraw'
                stderr_buf = io.StringIO()
                with contextlib.redirect_stderr(stderr_buf), self.assertRaises(SystemExit) as cm:
                    search_icons.main(['tke', '--size', bad_size, '--compose', str(out_path)])
                self.assertEqual(cm.exception.code, 2)
                self.assertFalse(out_path.exists(), f'bad size {bad_size} must not write a file')

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                icon_store.write_json(Path(tmp) / 'nan.json', {'x': float('nan')})
            self.assertFalse((Path(tmp) / 'nan.json').exists(), 'write_json must serialize before writing')

    def test_force_refresh_reuses_batch_memory_cache(self):
        from unittest import mock
        lib = {'type': 'excalidrawlib', 'version': 2, 'libraryItems': [
            {'id': 'i1', 'name': 'One', 'elements': sample_elements(prefix='a')},
            {'id': 'i2', 'name': 'Two', 'elements': sample_elements(prefix='b')},
        ]}
        calls = []

        def fake_load(rel, repo_root=None, cache_dir=None, force_refresh=False):
            calls.append(force_refresh)
            return lib, 'mock'

        cache = {}
        with mock.patch.object(icon_store, 'load_library', side_effect=fake_load):
            for item_id in ('i1', 'i2', 'i1', 'i2'):
                icon_store.get_library_item(
                    {'library': 'pkg/lib.excalidrawlib', 'itemId': item_id, 'title': item_id},
                    lib_cache=cache, force_refresh=True,
                )
            self.assertEqual(calls, [True], 'force_refresh must fetch once per library per batch, not per icon')

    def test_get_library_item_refreshes_stale_cache_on_miss(self):
        from unittest import mock
        old_lib = {'type': 'excalidrawlib', 'version': 2, 'libraryItems': [{'id': 'old', 'name': 'Old', 'elements': sample_elements()}]}
        new_lib = {'type': 'excalidrawlib', 'version': 2, 'libraryItems': [{'id': 'new-item', 'name': 'New', 'elements': sample_elements()}]}
        entry = {'library': 'pkg/lib.excalidrawlib', 'itemId': 'new-item', 'title': 'New'}
        calls = []

        def fake_load(rel, repo_root=None, cache_dir=None, force_refresh=False):
            calls.append(force_refresh)
            return (new_lib if force_refresh else old_lib), 'mock'

        with mock.patch.object(icon_store, 'load_library', side_effect=fake_load):
            got = icon_store.get_library_item(entry)
            self.assertEqual(got['id'], 'new-item')
            self.assertEqual(calls, [False, True])

    def test_variant_only_export_not_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            from unittest import mock
            idx_path = Path(tmp) / 'index.json'
            idx_path.write_text(json.dumps(synthetic_index()), encoding='utf-8')
            lib_path = Path(tmp) / 'mono.excalidrawlib'
            with mock.patch.object(icon_store, 'get_library_item', return_value={'name': '容器服务', 'elements': sample_elements()}):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = search_icons.main(['--variant', 'mono', '--export-lib', str(lib_path), '--index', str(idx_path)])
            self.assertEqual(code, 0)
            out = json.loads(buf.getvalue())
            self.assertEqual(out['matched'], 1)
            lib = json.loads(lib_path.read_text(encoding='utf-8'))
            self.assertEqual(len(lib['libraryItems']), 1)

    def test_layout_grid_non_origin_groups(self):
        g1 = sample_elements(prefix='a')
        g2 = sample_elements(prefix='b')
        for e in g1:
            e['x'] += 500
            e['y'] += 300
        for e in g2:
            e['x'] += 900
            e['y'] += 700
        flat = icon_store.layout_grid([g1, g2], cols=2, cell_width=200, cell_height=200, start_x=10, start_y=20)
        xs_g1 = [e['x'] for e in flat[:2]]
        xs_g2 = [e['x'] for e in flat[2:]]
        self.assertTrue(min(xs_g1) >= 9 and max(xs_g1) < 210)
        self.assertTrue(min(xs_g2) >= 209)
        ys = [e['y'] for e in flat]
        self.assertTrue(min(ys) >= 19 and max(ys) < 220)

    def test_install_collision_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = (Path(tmp) / 'home').resolve()
            home.mkdir()
            env = dict(os.environ)
            env.pop('CODEX_HOME', None)
            cmd = [sys.executable, '-B', str(SKILL_DIR / 'scripts' / 'install.py'), '--home', str(home)]
            r1 = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=tmp)
            self.assertEqual(r1.returncode, 0, r1.stderr)

            shared_skill = home / '.agents/skills/handdraw-tech-icons/SKILL.md'
            shared_skill.write_text(shared_skill.read_text(encoding='utf-8') + '\nlocal modification\n', encoding='utf-8')
            r2 = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=tmp)
            self.assertNotEqual(r2.returncode, 0)
            self.assertIn('FileExistsError', r2.stderr)
            self.assertIn('local modification', shared_skill.read_text(encoding='utf-8'))

        with tempfile.TemporaryDirectory() as tmp:
            home = (Path(tmp) / 'home2').resolve()
            conflict = home / '.codex/skills/handdraw-tech-icons'
            conflict.mkdir(parents=True)
            (conflict / 'KEEP.txt').write_text('user file', encoding='utf-8')
            env = dict(os.environ)
            env.pop('CODEX_HOME', None)
            r3 = subprocess.run(
                [sys.executable, '-B', str(SKILL_DIR / 'scripts' / 'install.py'), '--home', str(home)],
                capture_output=True, text=True, env=env, cwd=tmp,
            )
            self.assertNotEqual(r3.returncode, 0)
            self.assertEqual((conflict / 'KEEP.txt').read_text(encoding='utf-8'), 'user file')


if __name__ == '__main__':
    unittest.main(verbosity=2)
