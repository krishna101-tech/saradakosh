"""Synthetic-fixture tests for the New Discoveries corpus conversion pipeline."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from scripts.new_discoveries.converter import convert_corpus, sanitize_filename_component
from scripts.new_discoveries.epub_parser import parse_epub_blocks
from scripts.new_discoveries.pagination_repair import Block, repair_blocks
from scripts.new_discoveries.qa import inspect_markdown_file, scan_directory
from scripts.new_discoveries.rtf_parser import parse_rtf_blocks


def _build_synthetic_rtf(body_rtf: str) -> bytes:
    header = (
        r"{\rtf1\ansi\ansicpg1252\deff0{\fonttbl{\f0 Times New Roman;}}"
        "\n"
    )
    return (header + body_rtf + "\n}").encode("cp1252")


def _build_synthetic_epub(dest: Path, chapters: list[tuple[str, str]], extra_css: str = "") -> None:
    css = (
        ".block_1 { display: block; text-align: justify; }\n"
        ".block_7 { display: block; font-size: 0.83333em; text-align: justify; }\n"
        ".block_13 { display: block; text-align: center; }\n"
        + extra_css
    )
    manifest_items = [
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '<item id="css" href="stylesheet.css" media-type="text/css"/>',
    ]
    spine_items = []
    files = {"stylesheet.css": css, "META-INF/container.xml": (
        '<?xml version="1.0"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles>'
        '</container>'
    )}
    for i, (fname, html_body) in enumerate(chapters):
        mid = f"item{i}"
        manifest_items.append(f'<item id="{mid}" href="{fname}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="{mid}"/>')
        files[fname] = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<html xmlns="http://www.w3.org/1999/xhtml"><head>'
            '<link rel="stylesheet" type="text/css" href="stylesheet.css"/>'
            f'</head><body>{html_body}</body></html>'
        )
    files["content.opf"] = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="2.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Synthetic Book</dc:title></metadata>'
        f'<manifest>{"".join(manifest_items)}</manifest>'
        f'<spine toc="ncx">{"".join(spine_items)}</spine>'
        '</package>'
    )
    files["toc.ncx"] = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap></navMap></ncx>'
    )
    with zipfile.ZipFile(dest, "w") as zf:
        for nm, content in files.items():
            zf.writestr(nm, content.encode("utf-8"))


def test_repair_blocks_covers_all_pagination_patterns() -> None:
    vocab = {"philosophy", "heavy", "handedness", "supposed", "wentworth", "reverence", "spirituality", "postscript", "neither"}
    blocks = [
        # 1. Standalone '#' splitting hyphenated word
        Block("paragraph", "He spoke of philo-"),
        Block("page_break", "#"),
        Block("paragraph", "sophy and truth."),
        # 2. Standalone '#' across true hyphenated compound
        Block("paragraph", "Such heavy-"),
        Block("page_break", "#"),
        Block("paragraph", "handedness was rare."),
        # 3. Trailing inline '#' across interrupted em-dash
        Block("paragraph", "He hoped to stay over-#"),
        Block("paragraph", "Mlle. Blanc arrived tomorrow."),
        # 4. Unhyphenated mid-word split ('sup' + 'posed') and capitalized split ('Went' + 'worth')
        Block("paragraph", "He was sup"),
        Block("page_break", "#"),
        Block("paragraph", "posed to meet Thomas Went"),
        Block("page_break", "#"),
        Block("paragraph", "worth Higginson soon."),
        # 5. Sentence-end followed by '#' + new capitalized paragraph -> preserve paragraph boundary
        Block("paragraph", "The first morning ended peacefully."),
        Block("page_break", "#"),
        Block("paragraph", "The next afternoon brought many visitors."),
        # 6. Normal mid-sentence word boundary across '#'
        Block("paragraph", "Crowds gathered along the"),
        Block("page_break", "#"),
        Block("paragraph", "eastern avenue before noon."),
        # 7. Notes section with repeated header & inline p. 70 continuation
        Block("heading", "NOTES FOR CHAPTER ONE", level=2),
        Block("paragraph", "p. 70 * After leaving London she"),
        Block("page_break", "#"),
        Block("paragraph", "Page\tSymbol\t\t\t\t\tNote"),
        Block("paragraph", "p. 70 (contd.) did not know."),
        # 8. Legitimate Markdown heading preserved untouched
        Block("heading", "## Section Two", level=2),
    ]
    repaired, events = repair_blocks(blocks, vocab, volume=1, chapter_id="1-01 Synthetic.md")
    texts = [b.text for b in repaired]

    assert texts[0] == "He spoke of philosophy and truth."
    assert texts[1] == "Such heavy-handedness was rare."
    assert texts[2] == "He hoped to stay over-Mlle. Blanc arrived tomorrow."
    assert texts[3] == "He was supposed to meet Thomas Wentworth Higginson soon."
    assert texts[4] == "The first morning ended peacefully."
    assert texts[5] == "The next afternoon brought many visitors."
    assert texts[6] == "Crowds gathered along the eastern avenue before noon."
    assert texts[7] == "NOTES FOR CHAPTER ONE"
    assert texts[8] == "p. 70 * After leaving London she did not know."
    assert texts[9] == "## Section Two"
    assert any(ev.decision == "dehyphenate_split_word" for ev in events)
    assert any(ev.decision == "join_unhyphenated_split_word" for ev in events)
    assert any("strip_running_header" in ev.decision or "strip_header_at_break" in ev.decision for ev in events)
    assert any(ev.decision == "preserve_paragraph_boundary" for ev in events)


def test_rtf_and_epub_conversion_dry_run_idempotency_and_qa(tmp_path: Path) -> None:
    rtf_path = tmp_path / "synthetic_v1.rtf"
    epub_path = tmp_path / "synthetic_v2.epub"

    rtf_body = (
        r"\pard\qc CHAPTER ONE\par "
        r"\pard\qc DAWN AT THE HARBOR\par "
        r"\pard\qc 1\par "
        r"\pard\qj The morning {\i Light of Truth} shone across un\-known shores and every-"
        "\n"
        r"\par #\page "
        r"\pard\qj body watched the ship arrive.\super 1\nosupersub\par "
        r"\pard\li454\qj Quoted passage preserved inside a blockquote across-"
        "\n"
        r"\par #\page "
        r"\pard\li454\qj line breaks cleanly.\par "
        r"\pard\qc NOTES FOR CHAPTER ONE\par "
        r"\pard\qj Page\tab Symbol\tab Note\par "
        r"\pard\qj p. 12\tab *\tab Historical detail continuing "
        r"\par #\page "
        r"\pard\qj Page\tab Symbol\tab Note\par "
        r"\pard\qj 12 cont.\tab into the second page.\par "
    )
    rtf_path.write_bytes(_build_synthetic_rtf(rtf_body))

    _build_synthetic_epub(
        epub_path,
        chapters=[
            (
                "ch1.xhtml",
                '<h2>THE WORLD HARBOR</h2><p class="block_13">1</p>'
                '<p class="block_1">Every traveler spoke with <i>deep</i> rev-</p>'
                '<p class="block_1">#</p>',
            ),
            (
                "ch2.xhtml",
                '<p class="block_1">Synthetic Vol 2</p>'
                '<p class="block_1">erence about the scene.<sup class="calibre2">2</sup></p>'
                '<p class="block_7">Indented newspaper report from the daily press.</p>',
            ),
        ],
    )

    cfg = {
        "extra_vocab": ["everybody", "reverence"],
        "volumes": [
            {
                "volume": 1,
                "subtitle": "Part One",
                "format": "rtf",
                "primary_source": str(rtf_path),
                "units": [
                    {
                        "filename_stem": "1-01 Dawn at the Harbor",
                        "h1_title": "Chapter One: Dawn at the Harbor",
                        "unit_kind": "chapter",
                        "anchor_regex": r"^CHAPTER ONE$",
                        "skip_leading_matching": [r"^DAWN AT THE HARBOR$"],
                    }
                ],
            },
            {
                "volume": 2,
                "subtitle": "Part Two",
                "format": "epub",
                "primary_source": str(epub_path),
                "strip_titles": ["Synthetic Vol 2"],
                "units": [
                    {
                        "filename_stem": "2-01 The World Harbor",
                        "h1_title": "Chapter Nine: The World Harbor",
                        "unit_kind": "chapter",
                        "anchor_regex": r"^THE WORLD HARBOR$",
                    }
                ],
            },
        ],
    }

    stage_dir = tmp_path / "stage"
    manifest_path = tmp_path / "manifest.json"
    audit_path = tmp_path / "audit.json"

    # Dry-run writes nothing
    dry_res = convert_corpus(cfg, stage_dir=stage_dir, manifest_out=manifest_path, audit_out=audit_path, dry_run=True)
    assert dry_res["dry_run"] is True
    assert not stage_dir.exists()
    assert dry_res["total_files"] == 2

    # First real run
    run1 = convert_corpus(cfg, stage_dir=stage_dir, manifest_out=manifest_path, audit_out=audit_path, dry_run=False)
    assert run1["qa"]["overall_pass"] is True
    assert run1["qa"]["residual_hash_total"] == 0
    assert run1["qa"]["residual_header_total"] == 0

    ch1_text = (stage_dir / "1-01 Dawn at the Harbor.md").read_text(encoding="utf-8")
    ch2_text = (stage_dir / "2-01 The World Harbor.md").read_text(encoding="utf-8")

    assert ch1_text.startswith("# Chapter One: Dawn at the Harbor\n")
    assert "*Light of Truth*" in ch1_text
    assert "unknown shores" in ch1_text
    assert "everybody watched the ship arrive.<sup>1</sup>" in ch1_text
    assert "> Quoted passage preserved inside a blockquote across-line breaks cleanly." in ch1_text
    assert "## Notes for Chapter One" in ch1_text
    assert r"p. 12 \* Historical detail continuing into the second page." in ch1_text
    assert "Page Symbol Note" not in ch1_text

    assert ch2_text.startswith("# Chapter Nine: The World Harbor\n")
    assert "*deep* reverence about the scene.<sup>2</sup>" in ch2_text
    assert "Synthetic Vol 2" not in ch2_text
    assert "> Indented newspaper report from the daily press." in ch2_text

    # Unmarked note continuation, italics in Notes, and gutter leak tests
    mixed = [
        Block("heading", "Notes for Chapter Two", level=2),
        Block("paragraph", "p. 26 * For *Sample Biography* see *Archive Press*, p. 5 and perhaps"),
        Block("paragraph", "still is."),
        Block("paragraph", "p.278 **Reference Volume* discusses this."),
        Block("paragraph", "Condemn speaker for"),
        Block("page_break", "#"),
        Block("paragraph", "p.88 (contd.)"),
        Block("paragraph", "his ill health and between (contd) Miss A & B, very kind (contd.)&considerate, go back P· 75 to West."),
        Block("paragraph", "It was said to"),
        Block("paragraph", "p. 483 (cont) Miss M's credit."),
        Block("paragraph", 'He wrote of "boundless wisdom."'),
        Block("paragraph", "p. 52 I * In recent years."),
        Block("center", "---"),
    ]
    rep_mixed, _ = repair_blocks(mixed, {"conferences"}, volume=5, chapter_id="5-02.md")
    assert rep_mixed[0].kind == "heading"
    assert rep_mixed[1].text == "p. 26 * For *Sample Biography* see *Archive Press*, p. 5 and perhaps still is."
    assert rep_mixed[2].text == "p.278 **Reference Volume* discusses this."
    assert rep_mixed[3].text == "Condemn speaker for his ill health and between Miss A & B, very kind & considerate, go back to West."
    assert rep_mixed[4].text == "It was said to Miss M's credit."
    assert rep_mixed[5].text == 'He wrote of "boundless wisdom."'
    assert rep_mixed[6].text == "p. 52 I * In recent years."

    from scripts.new_discoveries.converter import _render_unit_markdown
    rendered = _render_unit_markdown({"h1_title": "Chapter Two: Test"}, [Block("heading", "CHAPTER TWO", level=1), *rep_mixed])
    assert "## Notes for Chapter Two" in rendered
    assert "For *Sample Biography* see *Archive Press*" in rendered
    assert "p.278 \\* *Reference Volume* discusses this." in rendered
    assert "\\*Sample" not in rendered
    assert "### ---" not in rendered
    assert "\n---\n" in rendered
    assert "p. 26 \\*" in rendered

    # Idempotency check: second run yields identical SHA-256 digests
    run2 = convert_corpus(cfg, stage_dir=stage_dir, manifest_out=manifest_path, audit_out=audit_path, dry_run=False)
    hashes1 = {f["filename"]: f["sha256"] for v in run1["volumes"] for f in v["files"]}
    hashes2 = {f["filename"]: f["sha256"] for v in run2["volumes"] for f in v["files"]}
    assert hashes1 == hashes2


def test_qa_detects_residual_markers_and_bad_filenames(tmp_path: Path) -> None:
    bad = tmp_path / "bad_filename.md"
    bad.write_bytes(b"Not an H1 title\n\nThis has a stray # marker inside prose and brok-\nen word.\n")
    res = inspect_markdown_file(bad)
    assert res.passed is False
    assert res.valid_filename is False
    assert res.has_single_h1_first_line is False
    assert len(res.residual_hash_lines) == 1
    assert len(res.mid_hyphen_leaks) == 1

    summary = scan_directory(tmp_path)
    assert summary["overall_pass"] is False
    assert "bad_filename.md" in summary["failed_files"]


def test_sanitize_filename_component() -> None:
    assert sanitize_filename_component("3-01 New York: Spring 1895 – I") == "3-01 New York - Spring 1895 - I"
    assert sanitize_filename_component("1-00-1 Publisher's Note") == "1-00-1 Publisher's Note"
