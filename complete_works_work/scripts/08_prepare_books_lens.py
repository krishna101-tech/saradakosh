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

CORPUS_ROOT = Path(r"G:\My Drive\Blog\Sources\Saradakosh")
BOOK_FOLDER = "Vivekananda Complete Works"
BOOK = {
    "id": "structure:book:vivekananda-complete-works",
    "title": "Vivekananda Complete Works",
    "language": "en",
    "order": 1,
}
OUT_REPORT = Path(
    r"C:\Saradakosh antigravity\.worktrees\cw-corpus\complete_works_work\reports\books_lens_audit.json"
)


def main() -> None:
    policies = load_sorting_policies()
    all_sources = capture_sources(CORPUS_ROOT)

    # Identify top-level folders in Saradakosh that validate with the CW manifest
    # (other legacy folders without sk:node comments or sk-structure.json are excluded from this check,
    #  without modifying any other folder on disk).
    top_dirs = sorted(d for d in all_sources.directories if "/" not in d and d != ".")
    included_dirs = set()
    skipped_unprepared_dirs = {}

    for d in top_dirs:
        if d == BOOK_FOLDER:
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
            skipped_unprepared_dirs[d] = str(exc)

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
    filtered_sources = SourceFiles(filtered_contents, filtered_dirs)

    manifest_path, output_bytes, parsed_corpus = prepare_book(filtered_sources, BOOK_FOLDER, BOOK, policies)
    manifest_obj = json.loads(output_bytes.decode("utf-8"))

    target = CORPUS_ROOT / manifest_path
    if filtered_sources.contents.get(manifest_path) != output_bytes:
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

    # Validate IndexService & RetrievalEngine on an isolated temp junction/directory copy of included dirs
    # (just for the book + parameter-registry.json) to prove real SQLite indexing succeeds!
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        iso_root = tmp_path / "corpus"
        iso_root.mkdir()
        (iso_root / "parameter-registry.json").write_bytes(all_sources.contents["parameter-registry.json"])
        iso_book_dir = iso_root / BOOK_FOLDER
        iso_book_dir.mkdir()
        for rel_path, raw in all_sources.contents.items():
            if rel_path.startswith(BOOK_FOLDER + "/"):
                dest_file = iso_root / rel_path
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                dest_file.write_bytes(raw)
        (iso_book_dir / "sk-structure.json").write_bytes(output_bytes)

        idx = IndexService(iso_root, tmp_path / "index.sqlite3", policies)
        idx.refresh(force=True)
        corpus_idx, status = idx.get()
        assert corpus_idx is not None and status["state"] == "ready", f"IndexService failed: {status}"
        engine = RetrievalEngine(corpus_idx)
        cw_result = engine.retrieve(BOOK["id"])
        nav = engine.navigation()
        books_lens_params = next((l["parameters"] for l in nav if l["id"] == "books"), [])
        obsolete_in_nav = [p["id"] for p in books_lens_params if p["id"].startswith("b:cw")]
        # Verify obsolete b:cw registry parameters have 0 matching passages cleanly
        obsolete_cw_counts = {
            pid: engine.retrieve(pid)["count"]
            for pid in ("b:cw", "b:cw/010", "b:cw/020", "b:cw/030")
            if pid in corpus_idx.parameters
        }

    report = {
        "manifest_path": str(target),
        "write_state": write_state,
        "book": BOOK,
        "documents_prepared": len(manifest_obj["documents"]),
        "total_nodes_prepared": sum(len(d["node_ids"]) for d in manifest_obj["documents"]),
        "included_corpus_folders": sorted(included_dirs),
        "preexisting_unprepared_folders_skipped": skipped_unprepared_dirs,
        "isolated_index_status": status,
        "retrieval_cw_book_count": cw_result["count"],
        "retrieval_cw_book_passages": len(cw_result["passages"]),
        "obsolete_b_cw_in_navigation": obsolete_in_nav,
        "obsolete_registry_b_cw_match_counts": obsolete_cw_counts,
        "pass": (
            len(manifest_obj["documents"]) == 1449
            and status["state"] == "ready"
            and status["documents"] == 1449
            and not obsolete_in_nav
            and obsolete_cw_counts == {"b:cw": 0, "b:cw/010": 0, "b:cw/020": 0, "b:cw/030": 0}
        ),
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
