"""Guard tests for scripts/assemble_site.py and scripts/verify_catalog.py (stdlib only)."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[2]
ASSEMBLE = ROOT / "scripts" / "assemble_site.py"
sys.path.insert(0, str(ROOT / "scripts"))
import assemble_site
import verify_catalog
sys.path.insert(0, str(ROOT / ".github" / "scripts"))
import verify_repo


def write_fake_site(site_dir):
    site_dir.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "styles.css", "app.js", "lib.mjs"):
        (site_dir / name).write_text(f"// {name}\n", encoding="utf-8")


class AssembleSiteGuardsTest(unittest.TestCase):
    def run_assemble(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ASSEMBLE), *args],
            capture_output=True, text=True, timeout=60,
        )

    def test_output_containing_frontend_refused_and_sources_survive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            site_dir = out_dir / "site"
            write_fake_site(site_dir)
            r = self.run_assemble("--site-dir", str(site_dir), "--out", str(out_dir), "--force")
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue((site_dir / "index.html").is_file(), "frontend source was deleted")
            self.assertTrue((site_dir / "app.js").is_file(), "frontend source was deleted")

    def test_output_inside_frontend_or_catalog_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "site"
            write_fake_site(site_dir)
            r1 = self.run_assemble("--site-dir", str(site_dir), "--out", str(site_dir / "dist"))
            self.assertNotEqual(r1.returncode, 0)
            r2 = self.run_assemble("--out", str(ROOT / "catalog" / "dist-test"))
            self.assertNotEqual(r2.returncode, 0)
            self.assertFalse((ROOT / "catalog" / "dist-test").exists())

    def test_output_inside_repo_other_than_default_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "site"
            write_fake_site(site_dir)
            target = ROOT / "tencent-cloud" / "not-a-site-out"
            r = self.run_assemble("--site-dir", str(site_dir), "--out", str(target))
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(target.exists())

    def test_temp_root_itself_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "site"
            write_fake_site(site_dir)
            temp_root = tempfile.gettempdir()
            sentinel = Path(temp_root) / "osk-sentinel-do-not-delete.txt"
            sentinel.write_text("keep me", encoding="utf-8")
            try:
                r = self.run_assemble("--site-dir", str(site_dir), "--out", temp_root, "--force")
                self.assertNotEqual(r.returncode, 0)
                self.assertTrue(sentinel.is_file())
                resolved_temp_root = Path(temp_root).resolve()
                with self.assertRaises(SystemExit):
                    assemble_site.prepare_out(resolved_temp_root, True)
                self.assertTrue(sentinel.is_file())
            finally:
                sentinel.unlink(missing_ok=True)

    def test_happy_path_self_contained_404_and_no_stray_catalog_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "fake-site"
            write_fake_site(site_dir)
            out_dir = Path(tmp) / "out"
            r = self.run_assemble("--site-dir", str(site_dir), "--out", str(out_dir))
            self.assertEqual(r.returncode, 0, r.stderr)
            summary = json.loads(r.stdout)
            self.assertGreater(summary["files"], 900)
            self.assertTrue((out_dir / "LICENSE").is_file() and (out_dir / "NOTICE.md").is_file())
            html404 = (out_dir / "404.html").read_text(encoding="utf-8")
            self.assertNotIn('src="./app.js"', html404)
            self.assertIn("home-link", html404)
            for it in json.loads((out_dir / "catalog" / "icons.json").read_text(encoding="utf-8"))["items"]:
                self.assertTrue((out_dir / it["preview"]).is_file(), it["preview"])
                self.assertTrue((out_dir / it["library"]).is_file(), it["library"])


class EmptyCustomDirPolicyTest(unittest.TestCase):
    def test_empty_custom_dir_allowed_and_unmarked_nonempty_protected(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            empty_custom = Path(tmp) / "my-custom-dist"
            empty_custom.mkdir()
            with mock.patch.object(assemble_site, "temp_roots", return_value=()):
                assemble_site.prepare_out(empty_custom.resolve(), False)
                self.assertTrue(empty_custom.is_dir())

                nonempty_custom = Path(tmp) / "user-data-dir"
                nonempty_custom.mkdir()
                keep = nonempty_custom / "important.txt"
                keep.write_text("keep", encoding="utf-8")
                with self.assertRaises(SystemExit):
                    assemble_site.prepare_out(nonempty_custom.resolve(), True)
                self.assertEqual(keep.read_text(encoding="utf-8"), "keep")

                (nonempty_custom / assemble_site.MARKER).write_text("marker\n", encoding="utf-8")
                assemble_site.prepare_out(nonempty_custom.resolve(), False)
                self.assertFalse(keep.exists(), "marker dir should be cleaned on idempotent rebuild")


class CatalogPurityTest(unittest.TestCase):
    def test_purity_rejects_stray_files_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat = Path(tmp)
            (cat / "icons.json").write_text("{}", encoding="utf-8")
            (cat / "previews" / "mono").mkdir(parents=True)
            (cat / "previews" / "mono" / "ok.svg").write_text("<svg/>", encoding="utf-8")
            verify_catalog.check_catalog_tree_purity(cat)

            (cat / "stray-notes.txt").write_text("unexpected", encoding="utf-8")
            with self.assertRaises(AssertionError):
                verify_catalog.check_catalog_tree_purity(cat)

        with tempfile.TemporaryDirectory() as tmp:
            cat = Path(tmp)
            (cat / "icons.json").write_text("{}", encoding="utf-8")
            (cat / "link.svg").symlink_to(Path(tmp).parent / "x.svg")
            with self.assertRaises(AssertionError):
                verify_catalog.check_catalog_tree_purity(cat)


class ZipPrivacyGuardTest(unittest.TestCase):
    def make_zip(self, path, entries):
        import zipfile
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in entries:
                z.writestr(name, data)

    def test_clean_nested_zip_passes(self):
        import io
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            inner_buf = io.BytesIO()
            with zipfile.ZipFile(inner_buf, "w") as iz:
                iz.writestr("hello.txt", b"public open source text")
            p = Path(tmp) / "clean.zip"
            self.make_zip(p, [("icons/a.svg", b"<svg/>"), ("nested/inner.zip", inner_buf.getvalue())])
            verify_repo.scan_zip_file(p)

    def test_backslash_and_nested_private_segments_rejected(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            for i, member in enumerate(("infra-icons\\private-note.txt", ".omr\\notes.txt", "a\\b.txt")):
                p = Path(tmp) / f"bs-{i}.zip"
                self.make_zip(p, [(member, b"content without hosts")])
                with self.assertRaises(AssertionError, msg=member):
                    verify_repo.scan_zip_file(p)

        for tracked in ("fixtures/infra-icons/brief.json", "sub/.omr/state.json", "nested/_site/out.txt", "a\\b.txt"):
            with self.assertRaises(AssertionError, msg=tracked):
                verify_repo.check_no_private_files([tracked])

    def test_private_member_paths_and_hosts_in_zip_and_nested_zip_fail(self):
        import io
        import zipfile
        marker = verify_repo.INTERNAL_HOST_MARKERS[0]
        cases = [
            [("infra-icons/private-note.txt", b"secret")],
            [(".omr/milestones.md", b"private")],
            [("docs/notes.txt", b"link " + marker + b" here")],
            [("../escape.txt", b"traversal")],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for i, entries in enumerate(cases):
                p = Path(tmp) / f"bad-{i}.zip"
                self.make_zip(p, entries)
                with self.assertRaises(AssertionError, msg=str(entries)):
                    verify_repo.scan_zip_file(p)

            inner_buf = io.BytesIO()
            with zipfile.ZipFile(inner_buf, "w") as iz:
                iz.writestr("nested-secret.txt", b"contains " + marker)
            p_nested = Path(tmp) / "bad-nested.zip"
            self.make_zip(p_nested, [("bundle.zip", inner_buf.getvalue())])
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(p_nested)

    def test_large_file_chunk_scan_catches_boundary_spanning_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = verify_repo.INTERNAL_HOST_MARKERS[0]
            data = b'A' * 60 + marker + b'B' * 60
            p = root / "large.bin"
            p.write_bytes(data)
            self.assertTrue(verify_repo.file_has_internal_host(p, chunk_bytes=64))
            p.write_bytes(b'clean content only')
            self.assertFalse(verify_repo.file_has_internal_host(p, chunk_bytes=16))

    def test_mixed_case_internal_host_rejected_in_files_and_zip(self):
        from unittest import mock
        mixed = ("see https://roblox".upper() + ".ATLASsIaN" + ".NET/wiki and " + "GITHUB.RBX" + ".COM/path").encode("utf-8")
        self.assertTrue(verify_repo.contains_internal_host(mixed))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.txt").write_bytes(mixed)
            with mock.patch.object(verify_repo, "ROOT", root):
                with self.assertRaises(AssertionError):
                    verify_repo.check_no_private_files(["note.txt"])
            p = root / "mixed.zip"
            self.make_zip(p, [("inside.txt", mixed)])
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(p)

    def test_nested_zip_depth_limit_rejects_uninspected_archive(self):
        import io
        import zipfile

        def zip_bytes(entries):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in entries:
                    z.writestr(name, data)
            return buf.getvalue()

        # depth 0 outer -> l1 (depth 1) -> l2 (depth 2) -> l3 (depth 3): clean l3 contents ARE inspected.
        l3 = zip_bytes([("plain.txt", b"public text")])
        l2 = zip_bytes([("l3.zip", l3)])
        l1 = zip_bytes([("l2.zip", l2)])
        outer_ok = zip_bytes([("l1.zip", l1)])
        with tempfile.TemporaryDirectory() as tmp:
            ok_path = Path(tmp) / "depth-ok.zip"
            ok_path.write_bytes(outer_ok)
            verify_repo.scan_zip_file(ok_path)

            # One deeper: a .zip member examined at depth 3 must be rejected, never skipped.
            l4 = zip_bytes([("level4-content.zip", zip_bytes([("hidden.txt", b"secret")]))])
            l3_deep = zip_bytes([("l4.zip", l4)])
            l2_deep = zip_bytes([("l3.zip", l3_deep)])
            l1_deep = zip_bytes([("l2.zip", l2_deep)])
            too_deep = zip_bytes([("l1.zip", l1_deep)])
            deep_path = Path(tmp) / "depth-too-deep.zip"
            deep_path.write_bytes(too_deep)
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(deep_path)

    def test_zip_budget_limit_rejects_oversized_uncompressed_content(self):
        budget = verify_repo.default_zip_budget()
        budget["max_bytes"] = 16
        with tempfile.TemporaryDirectory() as tmp:
            import zipfile
            p = Path(tmp) / "big.zip"
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("a.txt", b"x" * 4096)
            with zipfile.ZipFile(p) as zf:
                with self.assertRaises(AssertionError):
                    verify_repo._scan_zip_stream(zf, budget, 0, str(p))


class JsonEscapeAndEmbeddedPngTest(unittest.TestCase):
    @staticmethod
    def png_chunk(ctype, data):
        import struct
        import zlib
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    def make_png(self, extra_chunks):
        import zlib
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + self.png_chunk(b"IHDR", ihdr)
            + b"".join(extra_chunks)
            + self.png_chunk(b"IEND", b"")
        )

    def excalidraw_embedded_png(self, scene_json_text):
        import json
        import zlib
        compressed = zlib.compress(scene_json_text.encode("utf-8"))
        bstring = compressed.decode("latin1")
        payload = json.dumps(
            {"version": "1", "encoding": "bstring", "compressed": True, "encoded": bstring},
            ensure_ascii=False,
        ).encode("latin1")
        text_data = b"application/vnd.excalidraw+json\x00" + payload
        return self.make_png([self.png_chunk(b"tEXt", text_data)])

    def test_json_unicode_escape_caught_in_file_zip_and_across_chunks(self):
        esc_host = "roblox" + "\\" + "u002e" + "atlassian" + "\\" + "u002e" + "net"
        esc_all = "".join("\\u%04x" % ord(c) for c in verify_repo.INTERNAL_HOST_FRAGMENTS[0])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = root / "scene.excalidraw"
            scene.write_bytes(('{"link": "https://' + esc_host + '/wiki"}').encode("utf-8"))
            with mock.patch.object(verify_repo, "ROOT", root):
                with self.assertRaises(AssertionError):
                    verify_repo.check_no_private_files(["scene.excalidraw"])

            pzip = root / "escaped.zip"
            with zipfile.ZipFile(pzip, "w") as z:
                z.writestr("scene.excalidraw", ('{"link":"https://' + esc_host + '"}').encode("utf-8"))
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(pzip)

            all_esc_file = root / "all-escaped.txt"
            all_esc_file.write_bytes(b"X" * 31 + esc_all.encode("ascii") + b"Y" * 31)
            self.assertTrue(verify_repo.file_has_internal_host(all_esc_file, chunk_bytes=32))

    def test_embedded_scene_png_and_ztxt_checked_also_inside_zip(self):
        import io
        import zlib
        marker = "roblox" + ".atlassian.net"
        scene_plain = '{"type":"excalidraw","elements":[{"link":"https://' + marker + '/a"}]}'
        scene_escaped = scene_plain.replace(marker, "roblox" + "\\" + "u002e" + "atlassian.net")

        compressed_png = self.excalidraw_embedded_png(scene_escaped)
        with self.assertRaises(AssertionError):
            verify_repo.scan_png_bytes(compressed_png, "test-compressed-scene")

        legacy_text = scene_plain.encode("latin1")
        legacy_png = self.make_png([
            self.png_chunk(b"tEXt", b"application/vnd.excalidraw+json\x00" + legacy_text)
        ])
        with self.assertRaises(AssertionError):
            verify_repo.scan_png_bytes(legacy_png, "test-legacy-scene")

        ztxt_data = b"comment\x00\x00" + zlib.compress(("visit " + marker).encode("utf-8"))
        ztxt_png = self.make_png([self.png_chunk(b"zTXt", ztxt_data)])
        with self.assertRaises(AssertionError):
            verify_repo.scan_png_bytes(ztxt_png, "test-ztxt")

        with tempfile.TemporaryDirectory() as tmp:
            zp = Path(tmp) / "with-png.zip"
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("icons/preview.png", compressed_png)
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(zp)

        clean_png = self.make_png([self.png_chunk(b"tEXt", b"Software\x00OpenSketchKit tests")])
        verify_repo.scan_png_bytes(clean_png, "test-clean-png")

    def test_xml_entity_escaped_svg_checked_in_files_and_zip(self):
        m = "roblox"
        suffix = "atlassian" + "&#x2e;" + "net"
        svg_hex = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            f'<a href="https://{m}&#x2e;{suffix}/page">link</a>'
            '</svg>'
        ).encode("utf-8")
        svg_dec = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            f'<text>{m}&#46;{suffix}</text>'
            '</svg>'
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            for i, svg in enumerate((svg_hex, svg_dec)):
                with self.assertRaises(AssertionError, msg=f"svg case {i}"):
                    verify_repo.scan_svg_bytes(svg, f"entity-svg-{i}")
                root = Path(tmp) / f"case{i}"
                root.mkdir()
                (root / "icon.svg").write_bytes(svg)
                with mock.patch.object(verify_repo, "ROOT", root):
                    with self.assertRaises(AssertionError):
                        verify_repo.check_no_private_files(["icon.svg"])
                zp = root / "icons.zip"
                with zipfile.ZipFile(zp, "w") as z:
                    z.writestr("icons/icon.svg", svg)
                with self.assertRaises(AssertionError):
                    verify_repo.scan_zip_file(zp)

        named = f'<svg><text>{m}&period;' + "atlassian" + '&period;net</text></svg>'
        with self.assertRaises(AssertionError):
            verify_repo.scan_svg_bytes(named.encode("utf-8"), "named-entity")

        clean_svg = b'<svg xmlns="http://www.w3.org/2000/svg"><text>A &amp; B &lt;tag&gt;</text></svg>'
        verify_repo.scan_svg_bytes(clean_svg, "clean-entities")

    def test_packagers_produce_posix_member_names(self):
        import subprocess
        r = subprocess.run([sys.executable, "-B", str(ROOT / "tencent-cloud/scripts/package.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with zipfile.ZipFile(ROOT / "tencent-cloud/output/tencent-cloud-handdrawn.zip") as z:
            self.assertTrue(all("\\" not in n for n in z.namelist()))
        r2 = subprocess.run([sys.executable, "-B", str(ROOT / "skills/scripts/package_skill.py")],
                            capture_output=True, text=True)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        with zipfile.ZipFile(ROOT / "skills/output/handdraw-tech-icons.zip") as z:
            self.assertTrue(all("\\" not in n for n in z.namelist()))


class SvgSceneAndEmojiAndStandaloneRepackTest(unittest.TestCase):
    def test_emoji_surrogate_escapes_do_not_crash_and_ascii_still_checked(self):
        emoji_esc = "\\" + "ud83d" + "\\" + "ude00"
        clean = ('{"text": "' + emoji_esc + ' \\u4e2d\\u6587"}').encode("utf-8")
        self.assertFalse(verify_repo.contains_internal_host(clean))
        esc_host = "roblox" + "\\" + "u002e" + "atlassian.net"
        mixed = ('{"text": "' + emoji_esc + '", "link": "https://' + esc_host + '"}').encode("utf-8")
        self.assertTrue(verify_repo.contains_internal_host(mixed))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.json").write_bytes(clean)
            with mock.patch.object(verify_repo, "ROOT", root):
                verify_repo.check_no_private_files(["ok.json"])
                (root / "bad.excalidraw").write_bytes(mixed)
                with self.assertRaises(AssertionError):
                    verify_repo.check_no_private_files(["bad.excalidraw"])

    def make_svg_scene(self, scene_json, version="1"):
        import base64
        import zlib
        scene_json = scene_json.encode("utf-8")
        comp = zlib.compress(scene_json)
        payload_obj = json.dumps(
            {"version": "1", "encoding": "bstring", "compressed": True, "encoded": comp.decode("latin1")},
            ensure_ascii=False,
        )
        raw_for_b64 = payload_obj.encode("utf-8" if version == "1" else "latin1")
        b64 = base64.b64encode(raw_for_b64).decode("ascii")
        return (
            '<svg xmlns="http://www.w3.org/2000/svg"><!-- payload-type:application/vnd.excalidraw+json -->'
            f'<!-- payload-version:{version} --><!-- payload-start -->\n{b64}\n<!-- payload-end --></svg>'
        ).encode("utf-8")

    def test_svg_embedded_base64_scenes_checked_in_files_and_zip(self):
        marker = verify_repo.INTERNAL_HOST_FRAGMENTS[0]
        scene = '{"type":"excalidraw","elements":[{"link":"https://' + marker + '/x"}]}'
        for ver in ("1", "2"):
            svg = self.make_svg_scene(scene, version=ver)
            with self.assertRaises(AssertionError):
                verify_repo.scan_svg_bytes(svg, f"svg-v{ver}")
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "d.svg").write_bytes(svg)
                with mock.patch.object(verify_repo, "ROOT", root):
                    with self.assertRaises(AssertionError):
                        verify_repo.check_no_private_files(["d.svg"])
                zp = root / "d.zip"
                with zipfile.ZipFile(zp, "w") as z:
                    z.writestr("icons/d.svg", svg)
                with self.assertRaises(AssertionError):
                    verify_repo.scan_zip_file(zp)

        clean_svg = self.make_svg_scene('{"type":"excalidraw","elements":[{"text":"hello"}]}', version="1")
        verify_repo.scan_svg_bytes(clean_svg, "clean-svg")
        bad_svg = b'<svg><!-- payload-type:application/vnd.excalidraw+json --><!-- payload-start -->not-base64!!<!-- payload-end --></svg>'
        with self.assertRaises(AssertionError):
            verify_repo.scan_svg_bytes(bad_svg, "corrupt-svg")

    def test_standalone_extracted_zip_repackages_cleanly(self):
        import tempfile
        zip_src = ROOT / "tencent-cloud/output/tencent-cloud-handdrawn.zip"
        self.assertTrue(zip_src.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(zip_src) as z:
                z.extractall(tmp)
            script = Path(tmp) / "tencent-cloud/scripts/package.py"
            r1 = subprocess.run([sys.executable, "-B", str(script)], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = subprocess.run([sys.executable, "-B", str(script), "--check"], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stderr)


class PercentEncodingAndBudgetTest(unittest.TestCase):
    def test_percent_encoded_host_caught_everywhere(self):
        pct = "%" + "2e"
        encoded_url = "https://roblox" + pct + "atlassian" + pct + "net/wiki"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "link.excalidraw"
            p.write_bytes(('{"link":"' + encoded_url + '"}').encode("utf-8"))
            with mock.patch.object(verify_repo, "ROOT", root):
                with self.assertRaises(AssertionError):
                    verify_repo.check_no_private_files(["link.excalidraw"])

            zp = root / "z.zip"
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("scene.excalidraw", ('{"link":"' + encoded_url + '"}').encode("utf-8"))
            with self.assertRaises(AssertionError):
                verify_repo.scan_zip_file(zp)

            scene = '{"type":"excalidraw","elements":[{"link":"' + encoded_url + '"}]}'
            helper = JsonEscapeAndEmbeddedPngTest()
            png = helper.excalidraw_embedded_png(scene)
            with self.assertRaises(AssertionError):
                verify_repo.scan_png_bytes(png, "png-pct")

            svg_helper = SvgSceneAndEmojiAndStandaloneRepackTest()
            svg = svg_helper.make_svg_scene(scene)
            with self.assertRaises(AssertionError):
                verify_repo.scan_svg_bytes(svg, "svg-pct")

            full_pct = "".join("%" + format(ord(c), "02x") for c in verify_repo.INTERNAL_HOST_FRAGMENTS[0])
            f2 = root / "full-pct.txt"
            f2.write_bytes(b"Q" * 37 + full_pct.encode("ascii") + b"R" * 37)
            self.assertTrue(verify_repo.file_has_internal_host(f2, chunk_bytes=32))

    def test_decompressed_metadata_budget_accumulates_and_shares_with_zip(self):
        import io
        import zlib
        helper = JsonEscapeAndEmbeddedPngTest()
        chunk150 = helper.png_chunk(b"zTXt", b"k\x00\x00" + zlib.compress(b"A" * 150))
        two_chunks_png = helper.make_png([chunk150, chunk150])
        verify_repo.scan_png_bytes(two_chunks_png, "budget-ok", budget={"bytes": 0, "max_bytes": 400})
        with self.assertRaises(AssertionError):
            verify_repo.scan_png_bytes(two_chunks_png, "budget-over", budget={"bytes": 0, "max_bytes": 200})

        with tempfile.TemporaryDirectory() as tmp:
            zp = Path(tmp) / "png-budget.zip"
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("a.png", two_chunks_png)
            budget = {"bytes": 0, "max_bytes": 180, "members": 0, "max_members": 100}
            with zipfile.ZipFile(zp) as zf:
                with self.assertRaises(AssertionError):
                    verify_repo._scan_zip_stream(zf, budget, 0, str(zp))


if __name__ == "__main__":
    unittest.main(verbosity=2)
