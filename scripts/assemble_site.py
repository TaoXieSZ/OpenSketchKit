#!/usr/bin/env python3
"""Assemble a self-contained GitHub Pages static site into --out (default _site/).

Stdlib only, Python 3.9+. Copies the site/ frontend, catalog/ (icons.json +
previews), and every .excalidrawlib / preview SVG referenced by icons.json, then
re-verifies that all references resolve inside the output. Never reads or edits
site/ sources; --site-dir lets tests point at a fake frontend without touching it.
"""

import argparse
import fnmatch
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home().resolve()
REQUIRED_SITE_FILES = ["index.html", "styles.css", "app.js", "lib.mjs"]
MARKER = ".osk-site"
FALLBACK_404_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>页面未找到 · OpenSketchKit</title>
<style>body{margin:0;background:#f6f5f1;color:#1f2328;font:16px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;display:grid;place-items:center;min-height:100vh}main{text-align:center;padding:32px}a{display:inline-block;margin-top:12px;padding:10px 18px;background:#2f5d8a;color:#fff;border-radius:8px;text-decoration:none}</style>
</head><body><main><h1>页面未找到</h1><p>链接不存在或已失效。</p><a id="home-link" href="./">返回 OpenSketchKit 图标库</a></main>
<script>(function(){var p=location.pathname;var m=p.match(/^\\/[^/]+\\//);document.getElementById('home-link').href=(m&&m[0]!=='/')?m[0]:'/';})();</script>
</body></html>
"""


def temp_roots():
    roots = {Path("/tmp").resolve(), Path("/var/tmp").resolve(), Path(tempfile.gettempdir()).resolve()}
    return roots


def is_temp(p):
    return any(p == r or p.is_relative_to(r) for r in temp_roots())


def guard_rel(rel):
    assert not rel.startswith("/"), f"absolute reference: {rel}"
    assert ".." not in Path(rel).parts, f"path traversal: {rel}"
    assert not rel.startswith(("infra-icons/", ".omr/")), f"private reference: {rel}"


def prepare_out(out, force):
    # Hard refuses: never wipe the repo, its ancestors, root, home, temp roots, or the sources.
    if out in (ROOT, Path("/"), HOME) or out in temp_roots():
        raise SystemExit(f"refusing to use protected or temp root path as output (choose a dedicated subdir): {out}")
    if ROOT.is_relative_to(out):
        raise SystemExit(f"refusing to assemble into the repo or an ancestor: {out}")
    if out.exists():
        if not out.is_dir():
            raise SystemExit(f"--out is not a directory: {out}")
        entries = list(out.iterdir())
        if entries:
            has_marker = (out / MARKER).exists()
            if not (is_temp(out) or out.name == "_site" or has_marker):
                raise SystemExit(
                    f"refusing non-empty custom directory without {MARKER} marker: {out}\n"
                    "Pass an empty directory, a temp/'_site' dir, or a directory previously assembled by this tool."
                )
            if not (has_marker or force):
                raise SystemExit(
                    f"--out is not empty and has no {MARKER} marker: {out}\n"
                    "Pass an empty directory or add --force to overwrite a temp/'_site' directory."
                )
            for e in entries:
                if e.is_dir() and not e.is_symlink():
                    shutil.rmtree(e)
                else:
                    e.unlink()
    else:
        out.mkdir(parents=True)


def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser(description="Assemble the OpenSketchKit static site.")
    ap.add_argument("--out", default=str(ROOT / "_site"), help="output directory (default: _site/)")
    ap.add_argument("--site-dir", default=str(ROOT / "site"), help="frontend source dir (default: site/)")
    ap.add_argument("--force", action="store_true", help="overwrite a non-empty temp or _site output dir (unmarked custom dirs stay protected)")
    args = ap.parse_args()

    out = Path(args.out).expanduser().resolve()
    site_dir = Path(args.site_dir).expanduser().resolve()
    catalog_src = (ROOT / "catalog").resolve()

    # Refuse both containment directions so prepare_out can never delete its own sources.
    if out.is_relative_to(site_dir) or site_dir.is_relative_to(out):
        raise SystemExit(f"refusing --out overlapping frontend source directory: out={out}, site_dir={site_dir}")
    if out.is_relative_to(catalog_src) or catalog_src.is_relative_to(out):
        raise SystemExit(f"refusing --out overlapping catalog source directory: out={out}, catalog={catalog_src}")
    default_site_out = (ROOT / "_site").resolve()
    if out != default_site_out and out.is_relative_to(ROOT):
        raise SystemExit(f"refusing --out inside the repository other than default _site/: {out}")

    # Fail fast on missing frontend BEFORE touching the output dir.
    missing = [f for f in REQUIRED_SITE_FILES if not (site_dir / f).is_file()]
    assert not missing, "site frontend files missing: " + ", ".join(str(site_dir / m) for m in missing)

    icons_src = catalog_src / "icons.json"
    assert icons_src.is_file(), f"missing {icons_src}; run scripts/build_catalog.py first"

    prepare_out(out, args.force)

    # 1) Frontend: required files + other flat, non-test assets.
    for f in REQUIRED_SITE_FILES:
        copy_file(site_dir / f, out / f)
    for p in sorted(site_dir.iterdir()):
        if not p.is_file():
            continue
        n = p.name
        if n in REQUIRED_SITE_FILES or n.startswith("."):
            continue
        if fnmatch.fnmatch(n, "*.test.*") or n.startswith("README"):
            continue
        copy_file(p, out / n)

    # 2) Catalog index only; referenced previews are copied in step 3 (never copy stray files).
    copy_file(icons_src, out / "catalog" / "icons.json")

    # 3) Every referenced library and preview, preserving repo-relative paths.
    data = json.loads(icons_src.read_text(encoding="utf-8"))
    libraries = sorted({it["library"] for it in data["items"]})
    previews = sorted({it["preview"] for it in data["items"]})
    for rel in libraries + previews:
        guard_rel(rel)
        src = ROOT / rel
        assert src.is_file(), f"referenced file missing: {rel}"
        copy_file(src, out / rel)

    # 4) GitHub Pages niceties + marker. Self-contained 404 (no relative app.js/css to break on deep paths).
    for doc_name in ("LICENSE", "NOTICE.md"):
        doc_src = ROOT / doc_name
        assert doc_src.is_file(), f"missing {doc_src}"
        copy_file(doc_src, out / doc_name)
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "404.html").write_text(FALLBACK_404_HTML, encoding="utf-8")
    (out / MARKER).write_text("OpenSketchKit assembled site\n", encoding="utf-8")

    # 5) Post-verify: every reference resolves to a real file inside OUT.
    out_data = json.loads((out / "catalog/icons.json").read_text(encoding="utf-8"))
    for it in out_data["items"]:
        for rel in (it["library"], it["preview"]):
            guard_rel(rel)
            target = (out / rel).resolve()
            assert target.is_relative_to(out), f"reference escapes output: {rel}"
            assert target.is_file(), f"assembled reference missing: {rel}"

    # 6) Minimal frontend sanity (non-fatal; site/ is owned concurrently).
    index_html = (site_dir / "index.html").read_text(encoding="utf-8")
    if "app.js" not in index_html or "styles.css" not in index_html:
        print("warning: site/index.html may not reference app.js / styles.css", file=sys.stderr)

    files = [p for p in out.rglob("*") if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in files)
    print(json.dumps({
        "out": str(out),
        "files": len(files),
        "libraries": len(libraries),
        "bytes": total_bytes,
        "MiB": round(total_bytes / 1048576, 2),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()