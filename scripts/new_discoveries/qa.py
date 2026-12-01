"""Quality-assurance scanner for converted corpus Markdown chapters."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable

VALID_FILENAME_RE = re.compile(r"^[1-6]-(?:00-\d+|0[1-9]|[1-8]\d|9\d)\s+[^\\/:*?\"<>|]+\.md$")
HEADING_RE = re.compile(r"^#{1,6}\s+\S")
RESIDUAL_HEADER_RE = re.compile(
    r"^(?:Page\s+Symbol\s+Note|Volume\s+\d+\s+.+\bpage\s+\d+|New Discoveries 3)$",
    re.IGNORECASE | re.MULTILINE,
)
INLINE_NOTE_CONT_LEAK_RE = re.compile(
    r"(?:\(\s*[Cc][Oo][Nn][Tt][Dd]?\.?\s*\)(?!\s*:)|[Pp]·\s*\d+\s+(?=[a-z])|\b[Cc][Oo][Nn][Tt][Dd]\b|\s+d\.\)$|[^\s>][ \t]+[Pp]\.?\s*[\dIoO ]+\s+\\?\*[ \t]+[A-Z])",
    re.MULTILINE,
)


@dataclass
class FileQAResult:
    """QA check summary for a single output Markdown file."""

    filename: str
    sha256: str
    bytes_len: int
    words: int
    alpha_tokens: int
    has_single_h1_first_line: bool
    is_nfc: bool
    has_crlf: bool
    has_control_or_replacement: bool
    valid_filename: bool
    residual_hash_lines: list[str]
    residual_header_matches: list[str]
    mid_hyphen_leaks: list[str]
    note_cont_leaks: list[str]
    passed: bool


def inspect_markdown_file(path: Path) -> FileQAResult:
    """Validate formatting, encoding, naming, and pagination cleanliness of a Markdown file."""
    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    has_crlf = b"\r\n" in raw_bytes
    text = raw_bytes.decode("utf-8")
    is_nfc = unicodedata.normalize("NFC", text) == text
    has_bad_chars = ("\ufffd" in text) or bool(re.search(r"[\x00-\x08\x0b-\x1f]", text))

    lines = text.split("\n")
    nonempty = [ln for ln in lines if ln.strip()]
    h1_lines = [ln for ln in lines if re.match(r"^#\s+\S", ln)]
    has_single_h1_first = bool(nonempty and re.match(r"^#\s+\S", nonempty[0]) and len(h1_lines) == 1)

    residual_hashes: list[str] = []
    for ln in lines:
        s = ln.strip()
        if not s or HEADING_RE.match(s):
            continue
        if "#" in s:
            residual_hashes.append(s[:120])

    residual_headers = [m.group(0) for m in RESIDUAL_HEADER_RE.finditer(text)]
    empty_headings = [f"line:{idx+1}" for idx, ln in enumerate(lines) if re.fullmatch(r"#{1,6}\s*[-—–_ ]*", ln.strip())]
    crossline_hyphen_leaks = [
        m.group(0)
        for m in re.finditer(r"([A-Za-z]+)-\s*\n+\s*([a-z]{2,})", text)
        if not (len(m.group(1)) >= 5 and m.group(2) in {"the", "and", "or", "but", "to", "a", "an", "that", "which", "who", "of", "in", "for"})
    ]
    note_cont_leaks = [m.group(0) for m in INLINE_NOTE_CONT_LEAK_RE.finditer(text)]
    broken_italics = [
        ln[:60]
        for ln in lines
        if "\\*" in ln and re.search(r"\\\*[A-Za-z]", ln) and len(re.findall(r"(?<!\\)\*", ln)) % 2 == 1
    ]

    valid_name = bool(VALID_FILENAME_RE.match(path.name))
    words = len(text.split())
    alpha_tokens = len(re.findall(r"[A-Za-z0-9]+", text))

    passed = (
        valid_name
        and has_single_h1_first
        and is_nfc
        and not has_crlf
        and not has_bad_chars
        and not residual_hashes
        and not residual_headers
        and not empty_headings
        and not crossline_hyphen_leaks
        and not note_cont_leaks
        and not broken_italics
        and words > 20
    )

    return FileQAResult(
        filename=path.name,
        sha256=sha256,
        bytes_len=len(raw_bytes),
        words=words,
        alpha_tokens=alpha_tokens,
        has_single_h1_first_line=has_single_h1_first,
        is_nfc=is_nfc,
        has_crlf=has_crlf,
        has_control_or_replacement=has_bad_chars,
        valid_filename=valid_name,
        residual_hash_lines=residual_hashes[:10],
        residual_header_matches=(residual_headers + empty_headings)[:10],
        mid_hyphen_leaks=crossline_hyphen_leaks[:10],
        note_cont_leaks=(note_cont_leaks + broken_italics)[:10],
        passed=passed,
    )


def scan_directory(stage_dir: Path) -> dict:
    """Run QA across all ``.md`` files in ``stage_dir`` and return an aggregate summary."""
    md_files = sorted(stage_dir.glob("*.md"))
    results = [inspect_markdown_file(p) for p in md_files]
    seen_h1: dict[str, list[str]] = {}
    for p in md_files:
        first_line = p.read_text(encoding="utf-8").splitlines()[0].strip() if p.stat().st_size else ""
        seen_h1.setdefault(first_line, []).append(p.name)
    duplicate_h1 = {k: v for k, v in seen_h1.items() if len(v) > 1}

    failed_files = [r.filename for r in results if not r.passed]
    return {
        "file_count": len(results),
        "passed_count": sum(1 for r in results if r.passed),
        "failed_count": len(failed_files),
        "failed_files": failed_files,
        "duplicate_h1": duplicate_h1,
        "total_words": sum(r.words for r in results),
        "total_alpha_tokens": sum(r.alpha_tokens for r in results),
        "residual_hash_total": sum(len(r.residual_hash_lines) for r in results),
        "residual_header_total": sum(len(r.residual_header_matches) for r in results),
        "mid_hyphen_leak_total": sum(len(r.mid_hyphen_leaks) for r in results),
        "note_cont_leak_total": sum(len(r.note_cont_leaks) for r in results),
        "overall_pass": (len(failed_files) == 0 and len(duplicate_h1) == 0 and len(results) > 0),
        "files": [asdict(r) for r in results],
    }
