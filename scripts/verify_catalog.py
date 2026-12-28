#!/usr/bin/env python3
"""Validate catalog/icons.json and every source library / preview it references.

Stdlib only, Python 3.9+. Strictly about catalog/ and the source .excalidrawlib
files; it never reads site/ (owned concurrently by another agent). Prints a JSON
summary and exits 0 on success, or raises AssertionError (nonzero exit) on failure.
"""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog/icons.json"

ITEM_KEYS = {
    "id", "name", "title", "aliases", "collection", "style", "category",
    "variant", "tags", "preview", "library", "itemId", "sourceNote",
    "sourceUrl", "search",
}
NONEMPTY_STR = {
    "id", "name", "title", "collection", "style", "category", "variant",
    "preview", "library", "itemId", "sourceNote", "search",
}
ID_RE = re.compile(r"^[A-Za-z0-9:_-]+$")
FORBIDDEN_PREFIXES = ("infra-icons/", ".omr/")


def is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


def guard_path(rel, kind):
    assert isinstance(rel, str) and rel, f"{kind} path empty"
    assert not rel.startswith("/"), f"{kind} absolute path: {rel}"
    assert "\\" not in rel, f"{kind} backslash in path not allowed: {rel}"
    assert ".." not in Path(rel).parts, f"{kind} path traversal: {rel}"
    for pref in FORBIDDEN_PREFIXES:
        assert not rel.startswith(pref), f"{kind} references private area: {rel}"
    assert ".omr" not in Path(rel).parts and "infra-icons" not in Path(rel).parts, \
        f"{kind} references private area: {rel}"


def check_catalog_tree_purity(catalog_dir=None):
    catalog_dir = Path(catalog_dir) if catalog_dir is not None else ROOT / "catalog"
    for p in catalog_dir.rglob("*"):
        assert not p.is_symlink(), f"symlink not allowed under catalog/: {p}"
        if p.is_file():
            rel = p.relative_to(catalog_dir).as_posix()
            ok = rel == "icons.json" or (rel.startswith("previews/") and rel.endswith(".svg"))
            assert ok, f"unexpected file under catalog/ (only icons.json and previews/*.svg allowed): {rel}"


def main():
    assert CATALOG.is_file(), f"missing {CATALOG}"
    check_catalog_tree_purity()
    raw = CATALOG.read_bytes()
    data = json.loads(raw.decode("utf-8"))

    # ---- top level ----
    assert isinstance(data, dict), "catalog root must be an object"
    for key in ("schemaVersion", "name", "repository", "generatedBy", "counts",
                "styles", "collections", "categories", "items"):
        assert key in data, f"missing top-level key: {key}"
    assert data["schemaVersion"] == 1, "schemaVersion must be 1"
    assert isinstance(data["name"], str) and data["name"]
    assert isinstance(data["repository"], str) and data["repository"]
    assert data["generatedBy"] == "scripts/build_catalog.py"
    assert isinstance(data["styles"], list)
    assert isinstance(data["collections"], list)
    assert isinstance(data["categories"], list)
    assert isinstance(data["items"], list)

    styles = data["styles"]
    collections = data["collections"]
    categories = data["categories"]
    items = data["items"]

    style_ids = set()
    for s in styles:
        assert set(s) == {"id", "label"}, f"style keys: {s}"
        assert isinstance(s["id"], str) and s["id"] and isinstance(s["label"], str) and s["label"]
        assert s["id"] not in style_ids, f"duplicate style id {s['id']}"
        style_ids.add(s["id"])
    collection_ids = set()
    for c in collections:
        assert set(c) == {"id", "label", "description", "licenseNote", "sourceUrl"}, f"collection keys: {c}"
        for k in ("id", "label", "description", "licenseNote"):
            assert isinstance(c[k], str) and c[k], f"collection {c.get('id')} empty {k}"
        assert isinstance(c["sourceUrl"], str)
        assert c["id"] not in collection_ids, f"duplicate collection id {c['id']}"
        collection_ids.add(c["id"])
    category_ids = set()
    for c in categories:
        assert set(c) == {"id", "label"}, f"category keys: {c}"
        assert isinstance(c["id"], str) and c["id"] and isinstance(c["label"], str) and c["label"]
        assert c["id"] not in category_ids, f"duplicate category id {c['id']}"
        category_ids.add(c["id"])

    # ---- counts ----
    counts = data["counts"]
    assert set(counts) == {"items", "collections", "styles", "categories"}, f"counts keys: {counts}"
    assert counts["items"] == len(items), "counts.items mismatch"
    assert counts["collections"] == len(collections), "counts.collections mismatch"
    assert counts["styles"] == len(styles), "counts.styles mismatch"
    assert counts["categories"] == len(categories), "counts.categories mismatch"
    assert len(items) == 974, f"expected 974 items, got {len(items)}"

    # ---- items ----
    seen_ids = set()
    lib_cache = {}
    previews = set()
    libraries = set()
    for idx, it in enumerate(items):
        assert isinstance(it, dict), f"item {idx} not an object"
        assert set(it) == ITEM_KEYS, f"item {it.get('id')} key set mismatch: {set(it) ^ ITEM_KEYS}"
        for k in ITEM_KEYS:
            if k in ("aliases", "tags"):
                assert is_str_list(it[k]), f"item {it['id']} {k} must be list of non-empty strings"
            else:
                assert isinstance(it[k], str), f"item {it['id']} {k} must be str"
                if k in NONEMPTY_STR:
                    assert it[k].strip(), f"item {it['id']} empty {k}"
        assert len(it["aliases"]) == len(set(it["aliases"])), f"item {it['id']} duplicate aliases"
        assert ID_RE.match(it["id"]), f"item id not URL-safe: {it['id']}"
        assert it["id"] not in seen_ids, f"duplicate item id: {it['id']}"
        seen_ids.add(it["id"])
        assert it["variant"] in ("blue", "mono", "default"), f"item {it['id']} bad variant"
        assert it["collection"] in collection_ids, f"item {it['id']} unknown collection"
        assert it["style"] in style_ids, f"item {it['id']} unknown style"
        assert it["category"] in category_ids, f"item {it['id']} unknown category"
        assert it["search"] == it["search"].lower(), f"item {it['id']} search not lowercase"
        assert it["search"] == " ".join(it["search"].split()), f"item {it['id']} search not single-spaced"
        # search must actually contain the key query tokens (whitespace-normalized,
        # since some source names contain double spaces but search is single-spaced)
        for token in [it["name"], it["title"]] + it["aliases"]:
            norm = " ".join(token.lower().split())
            assert norm in it["search"], f"item {it['id']} search missing {token!r}"

        guard_path(it["library"], "library")
        guard_path(it["preview"], "preview")
        libraries.add(it["library"])
        previews.add(it["preview"])

        # library / itemId integrity (cached per path)
        lib_rel = it["library"]
        if lib_rel not in lib_cache:
            p = ROOT / lib_rel
            assert p.is_file(), f"library file missing: {lib_rel}"
            doc = json.loads(p.read_text(encoding="utf-8"))
            assert doc.get("type") == "excalidrawlib", f"library type wrong: {lib_rel}"
            lib_items = doc["libraryItems"]
            id_counts = {}
            by_id = {}
            for li in lib_items:
                id_counts[li["id"]] = id_counts.get(li["id"], 0) + 1
                by_id[li["id"]] = li
            lib_cache[lib_rel] = (id_counts, by_id)
        id_counts, by_id = lib_cache[lib_rel]
        iid = it["itemId"]
        assert id_counts.get(iid) == 1, f"itemId {iid} must appear exactly once in {lib_rel} (got {id_counts.get(iid, 0)})"
        li = by_id[iid]
        elems = li.get("elements")
        assert isinstance(elems, list) and len(elems) > 0, f"itemId {iid} in {lib_rel} has empty elements"
        elem_ids = [e["id"] for e in elems]
        assert len(elem_ids) == len(set(elem_ids)), f"itemId {iid} in {lib_rel} has duplicate element ids"

    # ---- previews ----
    for rel in sorted(previews):
        p = ROOT / rel
        assert p.is_file(), f"preview missing: {rel}"
        assert p.stat().st_size > 0, f"preview empty: {rel}"
        if rel.lower().endswith(".svg"):
            ET.fromstring(p.read_text(encoding="utf-8"))

    # ---- mono previews must not retain blue strokes ----
    mono_dir = ROOT / "catalog/previews/mono"
    if mono_dir.is_dir():
        for p in mono_dir.glob("*.svg"):
            txt = p.read_text(encoding="utf-8").lower()
            assert "#0052d9" not in txt and "#6c9dde" not in txt, f"mono preview still blue: {p}"

    summary = {
        "status": "passed",
        "items": len(items),
        "libraries": len(libraries),
        "previews": len(previews),
        "bytes": len(raw),
    }
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()