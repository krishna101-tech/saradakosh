#!/usr/bin/env python3
"""Independent automated completeness, filename, Unicode, SHA-256 destination,
source-to-Markdown coverage, and Books Lens sk-structure.json audit for:
  1. Ma Sarada Life (37 chapters)
  2. Ma Sarada Mayer Katha (23 chapters)
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
CORPUS_ROOT = Path(r"G:\My Drive\Blog\Sources\Saradakosh")
MANIFESTS_DIR = WORK_ROOT / "manifests"
REPORTS_DIR = WORK_ROOT / "reports"
SOURCES_DIR = WORK_ROOT / "sources"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

HTML_ENTITY_RE = re.compile(r"&(?:nbsp|amp|lt|gt|quot|#\d+|#x[0-9a-fA-F]+);")
NON_ASCII_RE = re.compile(r"[^\x20-\x7E]")
BENGALI_RE = re.compile(r"[\u0980-\u09FF]")


def audit_book(cfg: dict) -> dict:
    folder = cfg["folder"]
    dest_dir = CORPUS_ROOT / folder
    stage_dir = cfg["stage_dir"]
    manifest = json.loads(cfg["manifest_path"].read_text(encoding="utf-8"))
    chapters = manifest["chapters"]

    expected_names = [c["romanized_filename"] for c in chapters]
    expected_set = set(expected_names)
    actual_files = {p.name: p for p in dest_dir.glob("*.md")}
    subfolders = sorted(p.name for p in dest_dir.iterdir() if p.is_dir())
    non_md = sorted(p.name for p in dest_dir.iterdir() if p.is_file() and p.suffix.lower() != ".md")

    missing = sorted(expected_set - set(actual_files))
    extra = sorted(set(actual_files) - expected_set)

    sk_path = dest_dir / "sk-structure.json"
    sk_obj = json.loads(sk_path.read_text(encoding="utf-8")) if sk_path.exists() else None
    sk_paths = [d["path"] for d in sk_obj["documents"]] if sk_obj else []

    hash_mismatches = []
    filename_issues = []
    unicode_issues = []
    structure_issues = []
    dest_words = 0
    dest_chars = 0
    dest_bn_chars = 0

    for c in chapters:
        fn = c["romanized_filename"]
        if NON_ASCII_RE.search(fn) or BENGALI_RE.search(fn):
            filename_issues.append((fn, "non-ASCII or Bengali character in filename"))
        if any(ch in fn for ch in '<>:"/\\|?*'):
            filename_issues.append((fn, "illegal Windows filename character"))

        dst = actual_files.get(fn)
        src = stage_dir / fn
        if not dst:
            continue
        b_dst = dst.read_bytes()
        b_src = src.read_bytes()
        sha_dst = hashlib.sha256(b_dst).hexdigest()
        sha_src = hashlib.sha256(b_src).hexdigest()
        if sha_dst != sha_src or sha_dst != c["sha256"]:
            hash_mismatches.append(fn)

        if b"\x00" in b_dst:
            unicode_issues.append((fn, "NUL byte"))
        text = b_dst.decode("utf-8")
        if unicodedata.normalize("NFC", text) != text:
            unicode_issues.append((fn, "not NFC normalized"))
        if "\ufffd" in text:
            unicode_issues.append((fn, "U+FFFD replacement char"))
        if HTML_ENTITY_RE.search(text):
            unicode_issues.append((fn, "unresolved HTML entity"))
        if "<!-- sk:node" in text:
            structure_issues.append((fn, "unexpected sk:node comment"))

        lines = text.splitlines()
        h1s = [ln for ln in lines if ln.startswith("# ")]
        if not lines or not lines[0].startswith("# ") or len(h1s) != 1:
            structure_issues.append((fn, f"expected single H1 at line 1, got {len(h1s)}"))

        dest_words += len(text.split())
        dest_chars += len(text)
        dest_bn_chars += len(BENGALI_RE.findall(text))

    # Source HTML Bengali character coverage check (excluding TOC/header/page-number/disclaimer/UI)
    soup = BeautifulSoup(cfg["source_html"].read_text(encoding="utf-8"), "utf-8" if False else "html.parser")
    pages = soup.select(".page-body-container")
    src_bn_chars = 0
    for idx, pg in enumerate(pages):
        if idx in cfg["skip_containers"]:
            continue
        pg_clone = BeautifulSoup(str(pg), "html.parser")
        for sel in [".header", ".page-number", "figure", "figcaption", "details", "aside.sidebar"]:
            for el in pg_clone.select(sel):
                el.decompose()
        txt = pg_clone.get_text(" ", strip=True)
        txt = txt.replace("Disclaimer", "").replace("This HTML file has been generated with the assistance of AI.", "")
        src_bn_chars += len(BENGALI_RE.findall(txt))

    bn_coverage_ratio = round(dest_bn_chars / src_bn_chars, 4) if src_bn_chars else 0.0

    sk_ok = (
        sk_obj is not None
        and len(sk_paths) == len(expected_names)
        and set(sk_paths) == expected_set
    )

    passed = (
        not missing
        and not extra
        and not subfolders
        and not hash_mismatches
        and not filename_issues
        and not unicode_issues
        and not structure_issues
        and sk_ok
        and bn_coverage_ratio >= 0.97
    )

    return {
        "book": folder,
        "original_title": manifest["original_title"],
        "destination_folder": str(dest_dir),
        "expected_files": len(expected_names),
        "actual_md_files": len(actual_files),
        "missing_files": missing,
        "extra_files": extra,
        "subfolders": subfolders,
        "non_md_items": non_md,
        "hash_mismatches": hash_mismatches,
        "filename_issues": filename_issues,
        "unicode_issues": unicode_issues,
        "structure_issues": structure_issues,
        "sk_structure_present": sk_obj is not None,
        "sk_structure_documents": len(sk_paths),
        "sk_structure_nodes": sum(len(d["node_ids"]) for d in sk_obj["documents"]) if sk_obj else 0,
        "sk_structure_matches_files": sk_ok,
        "destination_total_words": dest_words,
        "destination_total_chars": dest_chars,
        "destination_bengali_chars": dest_bn_chars,
        "source_body_bengali_chars_est": src_bn_chars,
        "bengali_char_coverage_ratio": bn_coverage_ratio,
        "total_footnotes": manifest["total_footnotes"],
        "cross_page_paragraph_joins": manifest["cross_page_paragraph_joins"],
        "pass": passed,
    }


def main() -> int:
    configs = [
        {
            "folder": "Ma Sarada Life",
            "stage_dir": WORK_ROOT / "stage_life",
            "manifest_path": MANIFESTS_DIR / "ma_sarada_life_manifest.json",
            "source_html": SOURCES_DIR / "rkmvu_sarada.html",
            "skip_containers": {2, 3},
        },
        {
            "folder": "Ma Sarada Mayer Katha",
            "stage_dir": WORK_ROOT / "stage_mayer_katha",
            "manifest_path": MANIFESTS_DIR / "ma_sarada_mayer_katha_manifest.json",
            "source_html": SOURCES_DIR / "rkmvu_mayer_katha.html",
            "skip_containers": {0, 2, 3, 165},
        },
    ]

    results = [audit_book(c) for c in configs]
    overall_pass = all(r["pass"] for r in results)
    payload = {"overall_pass": overall_pass, "books": results}
    (REPORTS_DIR / "completeness_audit.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
