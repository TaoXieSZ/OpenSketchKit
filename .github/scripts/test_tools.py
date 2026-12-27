"""Guard tests for scripts/assemble_site.py and scripts/verify_catalog.py (stdlib only)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
