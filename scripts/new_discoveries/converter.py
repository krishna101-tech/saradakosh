"""Config-driven, idempotent converter from multi-volume RTF/EPUB sources to Markdown."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .epub_parser import parse_epub_blocks
from .pagination_repair import Block, BoundaryEvent, normalize_unicode, repair_blocks
from .qa import scan_directory
from .rtf_parser import parse_rtf_blocks

SAFE_FILENAME_REPLACEMENTS = (
    (":", " -"),
    ("/", "-"),
    ("\\", "-"),
    ("?", ""),
    ("*", ""),
    ('"', "'"),
    ("<", "("),
    (">", ")"),
    ("|", "-"),
    ("–", "-"),
    ("—", "-"),
)


def sanitize_filename_component(title: str) -> str:
    """Convert a published heading into a Windows- and URL-safe filename component."""
    out = normalize_unicode(title).strip()
    for bad, good in SAFE_FILENAME_REPLACEMENTS:
        out = out.replace(bad, good)
    out = re.sub(r"\s+", " ", out).strip(" .")
    out = re.sub(r"\s*-\s*-\s*", " - ", out)
    return out


def _strip_heading_markup(text: str) -> str:
    """Remove Markdown emphasis wrappers from a heading string."""
    s = text.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def _match_anchor(block: Block, pattern: str) -> bool:
    """Check whether a block matches an anchor regex after stripping pagination markers."""
    plain = _strip_heading_markup(block.text.replace("#", "")).strip()
    return bool(re.match(pattern, plain, re.IGNORECASE))


def build_vocab_from_blocks(block_lists: list[list[Block]]) -> dict[str, int]:
    """Build lowercase corpus vocabulary frequencies (words and hyphenated compounds)."""
    vocab: Counter[str] = Counter()
    for blks in block_lists:
        for b in blks:
            txt = b.text
            for w in re.findall(r"[A-Za-z]{2,}(?:-[A-Za-z]{2,})*", txt):
                vocab[w.lower()] += 1
    return dict(vocab)


def _segment_volume_units(
    blocks: list[Block],
    units_spec: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], list[Block]]]:
    """
    Slice ``blocks`` monotonically by ordered unit start regex anchors.

    Raises ``ValueError`` if any unit anchor cannot be matched in sequence.
    """
    anchors: list[int] = []
    cursor = 0
    for spec in units_spec:
        pat = spec["anchor_regex"]
        min_idx = spec.get("min_block_index", cursor)
        pos = max(cursor, min_idx)
        found = -1
        while pos < len(blocks):
            if _match_anchor(blocks[pos], pat):
                found = pos
                break
            pos += 1
        if found == -1:
            raise ValueError(f"Could not locate anchor for unit {spec['filename_stem']!r}: {pat!r}")
        anchors.append(found)
        cursor = found + 1

    segmented: list[tuple[dict[str, Any], list[Block]]] = []
    for idx, spec in enumerate(units_spec):
        start = anchors[idx]
        end = anchors[idx + 1] if idx + 1 < len(anchors) else len(blocks)
        segmented.append((spec, blocks[start:end]))
    return segmented


def _render_unit_markdown(
    spec: dict[str, Any],
    blocks: list[Block],
) -> str:
    """Render repaired ``Block`` items into UTF-8 Markdown starting with a single H1."""
    h1_title = normalize_unicode(spec["h1_title"]).strip()
    lines: list[str] = [f"# {h1_title}", ""]

    skip_leading = spec.get("skip_leading_matching", [])
    start_idx = 0
    # Drop the matched chapter number/title header blocks already promoted to H1
    if blocks:
        start_idx = 1
        while start_idx < len(blocks) and start_idx <= 3:
            cand = _strip_heading_markup(blocks[start_idx].text).strip()
            if any(re.match(p, cand, re.I) for p in skip_leading):
                start_idx += 1
            else:
                break

    in_notes = False
    for blk in blocks[start_idx:]:
        txt = normalize_unicode(blk.text).strip()
        if not txt:
            continue

        plain = _strip_heading_markup(txt)
        if not plain:
            continue

        # Notes section header -> H2
        if re.match(r"^(?:NOTES?\s+FOR\s+.+|Notes|Note\s+for\s+Prologue|endnotes)$", plain, re.I) and len(plain) < 80:
            in_notes = True
            heading_txt = "Notes" if plain.lower() in ("notes", "endnotes") else plain.title().replace("For ", "for ")
            lines.append(f"## {heading_txt}")
            lines.append("")
            continue

        # Escape standalone reference '*' markers inside Notes without touching valid *italic* spans
        if in_notes and "*" in txt:
            txt = re.sub(r"(?m)(^|\s|\d)(\*{1,3})(?=\s|$)", lambda m: m.group(1) + "\\*" * len(m.group(2)), txt)
            # If a bare note marker precedes an uppercase/italic span leaving odd '*' count (e.g. "P. 33 *This" or "p.278 **Mother India*"), escape just the reference '*'
            if re.match(r"^[Pp][·.]?\s*[\dIoO ]+\s*\*+[A-Z“\"‘]", txt) and len(re.findall(r"(?<!\\)\*", txt)) % 2 == 1:
                txt = re.sub(r"^([Pp][·.]?\s*[\dIoO ]+\s*)(\*{1,2})(?=[A-Z“\"‘])", lambda m: m.group(1) + ("\\*" if len(m.group(2)) == 1 else "\\* *"), txt, count=1)

        # Horizontal rules
        if blk.kind == "hr" or re.fullmatch(r"[-—–_* ]{3,}", plain):
            lines.append("---")
            lines.append("")
            continue

        # Numbered subsection breaks (1, 2, ... 19, I..VI) outside Notes
        if not in_notes and blk.kind in ("heading", "center", "paragraph") and re.fullmatch(r"(?:[1-9]|1[0-9]|I|II|III|IV|V|VI)", plain):
            lines.append(f"## {plain}")
            lines.append("")
            continue

        # Subheadings inside chapters (exclude addresses ending in '.', datelines/signatures containing superscripts or commas)
        is_subheading_like = (
            blk.kind == "heading"
            or (
                blk.kind == "center"
                and len(plain) < 100
                and not re.search(r"<sup>|,$|^p\.\s*\d+|^\(.*\)$", txt, re.I)
                and (plain.isupper() or not plain.endswith("."))
            )
        )
        if is_subheading_like:
            lvl = max(2, min(4, blk.level if blk.level >= 2 else 3))
            lines.append(f"{'#' * lvl} {plain}")
            lines.append("")
            continue

        # Literal '#' anywhere left inside prose (other than Markdown headings) would be a genuine content hash;
        # escape leading '#' at line start if it is a standalone prose line (e.g. '# 2' item)
        if blk.kind == "quote":
            q_lines = [f"> {qln.strip()}" if qln.strip() else ">" for qln in txt.splitlines()]
            lines.extend(q_lines)
            lines.append("")
        else:
            lines.append(txt)
            lines.append("")

    rendered = "\n".join(lines).rstrip() + "\n"
    rendered = re.sub(r"\n{3,}", "\n\n", rendered)
    return normalize_unicode(rendered)


def convert_corpus(
    config: dict[str, Any],
    stage_dir: Path,
    manifest_out: Path | None = None,
    audit_out: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute full corpus conversion from ``config`` and return summary metrics."""
    volumes_cfg: list[dict[str, Any]] = config["volumes"]
    parsed_volumes: list[tuple[dict[str, Any], list[Block], str]] = []

    for vcfg in volumes_cfg:
        src_path = Path(vcfg["primary_source"])
        src_bytes = src_path.read_bytes()
        src_sha256 = hashlib.sha256(src_bytes).hexdigest()
        fmt = vcfg["format"].lower()
        if fmt == "rtf":
            blocks = parse_rtf_blocks(src_bytes)
        elif fmt == "epub":
            blocks = parse_epub_blocks(src_path)
        else:
            raise ValueError(f"Unsupported format: {fmt}")
        parsed_volumes.append((vcfg, blocks, src_sha256))

    vocab = build_vocab_from_blocks([blks for _, blks, _ in parsed_volumes])
    # Augment vocab with common English words (for split-word checking)
    if vocab_extra := config.get("extra_vocab"):
        for w in vocab_extra:
            wl = w.lower()
            vocab[wl] = max(vocab.get(wl, 0), 10)

    if not dry_run:
        stage_dir.mkdir(parents=True, exist_ok=True)
        for existing in stage_dir.glob("*.md"):
            existing.unlink()

    all_events: list[dict[str, Any]] = []
    manifest_volumes: list[dict[str, Any]] = []
    output_files_manifest: list[dict[str, Any]] = []

    for vcfg, blocks, src_sha256 in parsed_volumes:
        vol_num = int(vcfg["volume"])
        segmented = _segment_volume_units(blocks, vcfg["units"])
        strip_titles = tuple(vcfg.get("strip_titles", []))

        src_alpha_tokens = sum(len(re.findall(r"[A-Za-z0-9]+", b.text)) for _, unit_blks in segmented for b in unit_blks)
        out_alpha_tokens = 0
        vol_files: list[dict[str, Any]] = []

        for spec, unit_blocks in segmented:
            stem = sanitize_filename_component(spec["filename_stem"])
            filename = f"{stem}.md"
            repaired_blocks, events = repair_blocks(
                unit_blocks,
                known_vocab=vocab,
                volume=vol_num,
                chapter_id=filename,
                strip_titles=strip_titles,
            )
            all_events.extend(asdict(ev) for ev in events)
            md_text = _render_unit_markdown(spec, repaired_blocks)
            md_bytes = md_text.encode("utf-8")
            md_sha = hashlib.sha256(md_bytes).hexdigest()
            out_tokens = len(re.findall(r"[A-Za-z0-9]+", md_text))
            out_alpha_tokens += out_tokens

            if not dry_run:
                (stage_dir / filename).write_bytes(md_bytes)

            frec = {
                "volume": vol_num,
                "filename": filename,
                "h1_title": spec["h1_title"],
                "unit_kind": spec.get("unit_kind", "chapter"),
                "sha256": md_sha,
                "bytes": len(md_bytes),
                "words": len(md_text.split()),
                "alpha_tokens": out_tokens,
                "boundary_events": len(events),
            }
            vol_files.append(frec)
            output_files_manifest.append(frec)

        manifest_volumes.append({
            "volume": vol_num,
            "subtitle": vcfg.get("subtitle", ""),
            "format": vcfg["format"],
            "primary_source_sha256": src_sha256,
            "primary_source_name": Path(vcfg["primary_source"]).name,
            "source_unit_alpha_tokens": src_alpha_tokens,
            "output_alpha_tokens": out_alpha_tokens,
            "token_delta": out_alpha_tokens - src_alpha_tokens,
            "files_count": len(vol_files),
            "files": vol_files,
        })

    qa_report = scan_directory(stage_dir) if not dry_run else {"dry_run": True}

    manifest = {
        "dry_run": dry_run,
        "total_files": len(output_files_manifest),
        "total_words": sum(f["words"] for f in output_files_manifest),
        "total_boundary_events": len(all_events),
        "decision_counts": _count_decisions(all_events),
        "volumes": manifest_volumes,
        "qa": qa_report,
    }

    if manifest_out and not dry_run:
        manifest_out.parent.mkdir(parents=True, exist_ok=True)
        manifest_out.write_bytes(json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"))
    if audit_out and not dry_run:
        audit_out.parent.mkdir(parents=True, exist_ok=True)
        audit_out.write_bytes(json.dumps(all_events, indent=2, ensure_ascii=False).encode("utf-8"))

    return manifest


def _count_decisions(events: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for ev in events:
        d = ev["decision"]
        counts[d] = counts.get(d, 0) + 1
    return counts


def main() -> None:
    """CLI entrypoint for corpus conversion."""
    parser = argparse.ArgumentParser(description="Convert New Discoveries sources into chapter-wise Markdown.")
    parser.add_argument("--config", type=Path, required=True, help="Path to private source JSON configuration.")
    parser.add_argument("--stage-dir", type=Path, required=True, help="Output staging directory.")
    parser.add_argument("--manifest-out", type=Path, default=None, help="Optional private conversion manifest JSON path.")
    parser.add_argument("--audit-out", type=Path, default=None, help="Optional private boundary repair audit JSON path.")
    parser.add_argument("--dry-run", action="store_true", help="Parse and verify without writing files.")
    args = parser.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    summary = convert_corpus(
        config=cfg,
        stage_dir=args.stage_dir,
        manifest_out=args.manifest_out,
        audit_out=args.audit_out,
        dry_run=args.dry_run,
    )
    print(json.dumps({
        "dry_run": summary["dry_run"],
        "total_files": summary["total_files"],
        "total_words": summary["total_words"],
        "total_boundary_events": summary["total_boundary_events"],
        "decision_counts": summary["decision_counts"],
        "qa_overall_pass": summary["qa"].get("overall_pass") if isinstance(summary["qa"], dict) else None,
        "qa_failed_files": summary["qa"].get("failed_files") if isinstance(summary["qa"], dict) else None,
    }, indent=2))


if __name__ == "__main__":
    main()
