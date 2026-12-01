#!/usr/bin/env python3
"""Synchronize staged Markdown files for Ma Sarada Life and Ma Sarada Mayer Katha
to Google Drive, generate & atomically publish sk-structure.json for both books
using C:\\saradakosh-experimental\\reader\\prepare.py, and validate isolated
IndexService + RetrievalEngine indexing.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from tempfile import mkstemp

sys.path.insert(0, r"C:\saradakosh-experimental")

from reader.corpus import SourceFiles, capture_sources, parse_sources  # noqa: E402
from reader.index import IndexService  # noqa: E402
from reader.prepare import prepare_book  # noqa: E402
from reader.retrieval import RetrievalEngine  # noqa: E402
from reader.web import load_sorting_policies  # noqa: E402

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
CORPUS_ROOT = Path(r"G:\My Drive\Blog\Sources\Saradakosh")
REPORTS_DIR = WORK_ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

BOOKS = [
    {
        "stage_dir": WORK_ROOT / "stage_life",
        "manifest_path": WORK_ROOT / "manifests" / "ma_sarada_life_manifest.json",
        "folder": "Ma Sarada Life",
        "book": {
            "id": "structure:book:ma-sarada-life",
            "title": "Ma Sarada Life",
            "language": "bn",
            "order": 3,
        },
    },
    {
        "stage_dir": WORK_ROOT / "stage_mayer_katha",
        "manifest_path": WORK_ROOT / "manifests" / "ma_sarada_mayer_katha_manifest.json",
        "folder": "Ma Sarada Mayer Katha",
        "book": {
            "id": "structure:book:ma-sarada-mayer-katha",
            "title": "Ma Sarada Mayer Katha",
            "language": "bn",
            "order": 4,
        },
    },
]


def sync_folder(stage_dir: Path, dest_dir: Path) -> dict:
    dest_dir.mkdir(parents=True, exist_ok=True)
    expected = {p.name: p for p in sorted(stage_dir.glob("*.md"))}
    copied = 0
    unchanged = 0
    for idx, (fn, src) in enumerate(expected.items(), 1):
        dst = dest_dir / fn
        src_bytes = src.read_bytes()
        src_hash = hashlib.sha256(src_bytes).hexdigest()
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == src_hash:
            unchanged += 1
        else:
            tmp = dest_dir / f".tmp_{idx}.md"
            tmp.write_bytes(src_bytes)
            os.replace(tmp, dst)
            copied += 1

    # Verify no stray/extra .md files
    actual_mds = {p.name: p for p in dest_dir.glob("*.md")}
    extra = sorted(set(actual_mds) - set(expected))
    missing = sorted(set(expected) - set(actual_mds))
    hash_mismatches = []
    for fn, src in expected.items():
        dst = actual_mds.get(fn)
        if dst and hashlib.sha256(dst.read_bytes()).hexdigest() != hashlib.sha256(src.read_bytes()).hexdigest():
            hash_mismatches.append(fn)
    subfolders = sorted(p.name for p in dest_dir.iterdir() if p.is_dir())
    return {
        "destination": str(dest_dir),
        "expected_files": len(expected),
        "actual_files": len(actual_mds),
        "copied": copied,
        "unchanged": unchanged,
        "missing": missing,
        "extra": extra,
        "hash_mismatches": hash_mismatches,
        "subfolders": subfolders,
        "pass": not missing and not extra and not hash_mismatches and not subfolders and len(actual_mds) == len(expected),
    }


def prepare_and_validate() -> dict:
    policies = load_sorting_policies()
    all_sources = capture_sources(CORPUS_ROOT)

    # Include all valid/prepared folders in Saradakosh (excluding legacy unprepared folders)
    top_dirs = sorted(d for d in all_sources.directories if "/" not in d and d != ".")
    included_dirs = set()
    skipped_dirs = {}
    target_folders = {b["folder"] for b in BOOKS}

    for d in top_dirs:
        if d in target_folders:
            included_dirs.add(d)
            continue
        sub_contents = {
            k: v
            for k, v in all_sources.contents.items()
            if k == "parameter-registry.json" or k == d or k.startswith(d + "/")
        }
        sub_dirs = {sub for sub in all_sources.directories if sub == d or sub.startswith(d + "/")}
        try:
            parse_sources(SourceFiles(sub_contents, sub_dirs), policies)
            included_dirs.add(d)
        except Exception as exc:
            skipped_dirs[d] = str(exc)

    filtered_contents = {
        k: v
        for k, v in all_sources.contents.items()
        if k == "parameter-registry.json"
        or any(k == d or k.startswith(d + "/") for d in included_dirs)
    }
    filtered_dirs = {
        sub
        for sub in all_sources.directories
        if any(sub == d or sub.startswith(d + "/") for d in included_dirs)
    }
    working_contents = dict(filtered_contents)

    book_results = {}
    ready_dirs = set(included_dirs) - target_folders
    for cfg in BOOKS:
        folder = cfg["folder"]
        book = cfg["book"]
        ready_dirs.add(folder)
        step_contents = {
            k: v
            for k, v in working_contents.items()
            if k == "parameter-registry.json"
            or any(k == d or k.startswith(d + "/") for d in ready_dirs)
        }
        step_dirs = {
            sub
            for sub in filtered_dirs
            if any(sub == d or sub.startswith(d + "/") for d in ready_dirs)
        }
        manifest_rel, output_bytes, _ = prepare_book(
            SourceFiles(step_contents, step_dirs), folder, book, policies
        )
        working_contents[manifest_rel] = output_bytes
        manifest_obj = json.loads(output_bytes.decode("utf-8"))

        target = CORPUS_ROOT / manifest_rel
        if all_sources.contents.get(manifest_rel) != output_bytes:
            descriptor, temporary = mkstemp(dir=target.parent, prefix=".sk-structure-", suffix=".tmp")
            candidate = Path(temporary)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(output_bytes)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(candidate, target)
            finally:
                candidate.unlink(missing_ok=True)
            write_state = "written"
        else:
            write_state = "unchanged"

        book_results[folder] = {
            "manifest_path": str(target),
            "write_state": write_state,
            "book": book,
            "documents_prepared": len(manifest_obj["documents"]),
            "total_nodes_prepared": sum(len(d["node_ids"]) for d in manifest_obj["documents"]),
        }

    # Validate isolated SQLite IndexService & RetrievalEngine across BOTH new books
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        iso_root = tmp_path / "corpus"
        iso_root.mkdir()
        (iso_root / "parameter-registry.json").write_bytes(all_sources.contents["parameter-registry.json"])
        for cfg in BOOKS:
            folder = cfg["folder"]
            for rel_path, raw in working_contents.items():
                if rel_path.startswith(folder + "/"):
                    dest = iso_root / rel_path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(raw)

        idx = IndexService(iso_root, tmp_path / "index.sqlite3", policies)
        idx.refresh(force=True)
        corpus_idx, status = idx.get()
        assert corpus_idx is not None and status["state"] == "ready", f"IndexService failed: {status}"
        engine = RetrievalEngine(corpus_idx)
        nav = engine.navigation()
        books_lens_params = {p["id"]: p for p in next((l["parameters"] for l in nav if l["id"] == "books"), [])}

        for cfg in BOOKS:
            folder = cfg["folder"]
            bid = cfg["book"]["id"]
            res = engine.retrieve(bid)
            assert bid in books_lens_params, f"{bid} missing from Books Lens navigation"
            book_results[folder]["retrieval_count"] = res["count"]
            book_results[folder]["retrieval_passages"] = len(res["passages"])
            book_results[folder]["in_books_lens_nav"] = True

    return {
        "included_corpus_folders": sorted(included_dirs),
        "skipped_preexisting_folders": skipped_dirs,
        "isolated_index_status": status,
        "books": book_results,
        "pass": status["state"] == "ready" and all(v["in_books_lens_nav"] for v in book_results.values()),
    }


def main() -> int:
    sync_results = {}
    for cfg in BOOKS:
        sync_results[cfg["folder"]] = sync_folder(cfg["stage_dir"], CORPUS_ROOT / cfg["folder"])
    lens_results = prepare_and_validate()
    out = {"sync": sync_results, "books_lens": lens_results}
    (REPORTS_DIR / "sync_and_books_lens_audit.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if (all(s["pass"] for s in sync_results.values()) and lens_results["pass"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
