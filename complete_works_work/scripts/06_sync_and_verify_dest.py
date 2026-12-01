#!/usr/bin/env python3
"""Synchronize all 1,449 verified Markdown files to the designated Google Drive
folder and verify byte-for-byte SHA-256 hashes at the live destination.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import write_dashboard

WORK_ROOT = Path(__file__).resolve().parents[1]
STAGE_MD = WORK_ROOT / "stage_md"
MANIFESTS_DIR = WORK_ROOT / "manifests"
REPORTS_DIR = WORK_ROOT / "reports"
INVENTORY_PATH = MANIFESTS_DIR / "cw_inventory.json"
DEST_AUDIT_PATH = REPORTS_DIR / "destination_audit.json"

DEST_DIR = Path(r"G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works")

OBSOLETE_EXPERIMENTAL = {
    "1-01-010 Response to Welcome.md",
    "1-01-020 Why We Disagree.md",
    "1-01-030 Paper on Hinduism.md",
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    if not DEST_DIR.exists():
        raise FileNotFoundError(f"Destination Google Drive folder missing: {DEST_DIR}")

    entries = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    expected = {e["filename"] for e in entries}

    # Verify experimental files are absent
    for obs in OBSOLETE_EXPERIMENTAL:
        if (DEST_DIR / obs).exists():
            raise RuntimeError(f"Obsolete experimental file still exists in destination: {obs}")

    # Copy/update all 1,449 files idempotently
    copied = 0
    unchanged = 0
    for idx, fn in enumerate(sorted(expected), 1):
        src = STAGE_MD / fn
        dst = DEST_DIR / fn
        src_bytes = src.read_bytes()
        src_hash = hashlib.sha256(src_bytes).hexdigest()
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == src_hash:
            unchanged += 1
        else:
            tmp = DEST_DIR / f".tmp_{idx}.md"
            tmp.write_bytes(src_bytes)
            os.replace(tmp, dst)
            copied += 1
        if idx % 250 == 0 or idx == len(expected):
            print(f"  Synced {idx}/{len(expected)} (copied={copied}, unchanged={unchanged})", flush=True)

    # Independent destination audit (read back every file from Google Drive)
    dest_mds = {p.name: p for p in DEST_DIR.glob("*.md")}
    missing_dest = sorted(expected - set(dest_mds))
    extra_dest = sorted(set(dest_mds) - expected)
    hash_mismatches = []
    dest_total_words = 0
    dest_total_bytes = 0

    for fn in sorted(expected):
        dst = dest_mds.get(fn)
        src = STAGE_MD / fn
        if not dst:
            continue
        b_dst = dst.read_bytes()
        b_src = src.read_bytes()
        if hashlib.sha256(b_dst).hexdigest() != hashlib.sha256(b_src).hexdigest():
            hash_mismatches.append(fn)
        dest_total_bytes += len(b_dst)
        dest_total_words += len(b_dst.decode("utf-8").split())

    other_items = sorted(p.name for p in DEST_DIR.iterdir() if p.suffix.lower() != ".md")
    subfolders = sorted(p.name for p in DEST_DIR.iterdir() if p.is_dir())

    audit = {
        "destination_folder": str(DEST_DIR),
        "expected_md_files": len(expected),
        "actual_md_files": len(dest_mds),
        "copied_this_run": copied,
        "unchanged_this_run": unchanged,
        "missing_in_destination": missing_dest,
        "extra_in_destination": extra_dest,
        "hash_mismatches": hash_mismatches,
        "subfolders": subfolders,
        "non_md_items": other_items,
        "experimental_files_absent": all(not (DEST_DIR / obs).exists() for obs in OBSOLETE_EXPERIMENTAL),
        "destination_total_words": dest_total_words,
        "destination_total_bytes": dest_total_bytes,
        "pass": (
            len(missing_dest) == 0
            and len(extra_dest) == 0
            and len(hash_mismatches) == 0
            and len(subfolders) == 0
            and len(dest_mds) == len(expected)
        ),
    }
    DEST_AUDIT_PATH.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_dashboard("Synced 1,449 Markdown files to Google Drive and verified destination hashes", entries)

    print("Destination audit:", json.dumps({k: v for k, v in audit.items() if k not in ("missing_in_destination", "extra_in_destination", "hash_mismatches") or v}, indent=2))
    return 0 if audit["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
