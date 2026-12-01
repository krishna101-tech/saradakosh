#!/usr/bin/env python3
"""Snapshot metadata of obsolete experimental chapter files and delete them safely."""

import hashlib
import json
import re
from pathlib import Path

DEST_DIR = Path(r"G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works")
REGISTRY_PATH = Path(r"G:\My Drive\Blog\Sources\Saradakosh\parameter-registry.json")
OUT_PATH = Path(__file__).resolve().parents[1] / "reports" / "deleted_experimental_files.json"

EXPERIMENTAL_FILES = [
    "1-01-010 Response to Welcome.md",
    "1-01-020 Why We Disagree.md",
    "1-01-030 Paper on Hinduism.md",
]


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    record: dict = {
        "destination_folder": str(DEST_DIR),
        "deleted_files": [],
        "obsolete_registry_entries": {},
        "remaining_files": [],
    }

    for fn in EXPERIMENTAL_FILES:
        p = DEST_DIR / fn
        if p.exists():
            data = p.read_bytes()
            txt = data.decode("utf-8")
            nodes = re.findall(r"<!--\s*sk:node\s+(\{.*?\})\s*-->", txt)
            record["deleted_files"].append({
                "filename": fn,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "sk_node_count": len(nodes),
                "root_metadata": json.loads(nodes[0]) if nodes else None,
                "status": "deleted",
            })
            p.unlink()
            print(f"Deleted: {p}")
        else:
            record["deleted_files"].append({"filename": fn, "status": "already_absent"})
            print(f"Already absent: {p}")

    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8-sig"))
    for k, v in reg.get("parameters", {}).items():
        if k == "b:cw" or k.startswith("b:cw/"):
            record["obsolete_registry_entries"][k] = v

    record["remaining_files"] = sorted(x.name for x in DEST_DIR.iterdir())
    OUT_PATH.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Audit written to: {OUT_PATH}")
    print(f"Remaining in destination: {record['remaining_files']}")


if __name__ == "__main__":
    main()
