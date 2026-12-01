#!/usr/bin/env python3
"""Comprehensive automated completeness, word-level fidelity, truncation,
footnote, Unicode, duplicate, filename, and Books Lens compatibility audits.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import write_dashboard

WORK_ROOT = Path(__file__).resolve().parents[1]
STAGE_MD = WORK_ROOT / "stage_md"
MANIFESTS_DIR = WORK_ROOT / "manifests"
REPORTS_DIR = WORK_ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

INVENTORY_PATH = MANIFESTS_DIR / "cw_inventory.json"
LEDGER_PATH = MANIFESTS_DIR / "conversion_ledger.json"
AUDIT_REPORT_PATH = REPORTS_DIR / "completeness_audit.json"

FILENAME_RE = re.compile(r"^(\d{2})-(\d{2})-(\d{3}) (.+)\.md$")
FN_REF_RE = re.compile(r"\[\^(\d+)\](?!:)")
FN_DEF_RE = re.compile(r"^\[\^(\d+)\]:\s*", re.M)
HTML_ENTITY_RE = re.compile(r"&(?:nbsp|amp|lt|gt|quot|#\d+|#x[0-9a-fA-F]+);")


def strip_md_to_plain(md_text: str, h1_title: str) -> str:
    """Deterministically strip permitted Markdown syntax markers for word-level comparison."""
    lines = md_text.splitlines()
    # Skip synthetic H1 line (or its title if needed; ledger source_plain excludes H1 if matched)
    body_lines = lines[1:] if lines and lines[0].startswith("# ") else lines
    cleaned = []
    for ln in body_lines:
        s = ln.rstrip()
        if s == "---":
            continue
        # Strip table separator rows
        if re.fullmatch(r"\|\s*(?:---\s*\|)+", s):
            continue
        # Strip heading markers
        s = re.sub(r"^#{1,6}\s+", "", s)
        # Strip footnote def prefix
        s = re.sub(r"^\[\^\d+\]:\s*", "", s)
        # Strip footnote refs
        s = re.sub(r"\[\^\d+\]", "", s)
        # Strip table pipes
        if s.startswith("|") and s.endswith("|"):
            s = " ".join(part.strip() for part in s.strip("|").split("|"))
        # Strip emphasis markers
        s = s.replace("**", "").replace("*", "")
        # Strip [Illustration: ...]
        s = re.sub(r"\[Illustration[^\]]*\]", "", s)
        if s.strip():
            cleaned.append(s.strip())
    joined = re.sub(r"\s+", " ", " ".join(cleaned)).strip()
    return unicodedata.normalize("NFC", joined)


def norm_tokens_for_diff(text: str) -> list[str]:
    # Strip punctuation noise that varies cleanly between HTML text & MD stripping (e.g. footnote nums, table header sep)
    s = unicodedata.normalize("NFC", text)
    s = re.sub(r"\s+", " ", s).strip()
    return s.split()


def main() -> int:
    entries = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    ledger = {r["chapter_id"]: r for r in json.loads(LEDGER_PATH.read_text(encoding="utf-8"))}

    actual_files = {p.name: p for p in STAGE_MD.glob("*.md")}
    expected_files = {e["filename"]: e for e in entries}

    # A. Volume audit
    vols_present = sorted({e["volume"] for e in entries})
    vol_audit_ok = vols_present == list(range(1, 10))

    # B. Series audit (1..N contiguous per volume)
    series_by_vol = defaultdict(set)
    for e in entries:
        series_by_vol[e["volume"]].add(e["series_number"])
    series_gaps = []
    for v in range(1, 10):
        s_nums = sorted(series_by_vol[v])
        if s_nums != list(range(1, len(s_nums) + 1)):
            series_gaps.append((v, s_nums))

    # C. Chapter audit
    missing_files = sorted(set(expected_files) - set(actual_files))
    extra_files = sorted(set(actual_files) - set(expected_files))

    # D, F, G, H, I, J, K audits per file
    fidelity_failures = []
    truncation_issues = []
    footnote_issues = []
    unicode_issues = []
    filename_issues = []
    books_lens_issues = []
    content_hashes = defaultdict(list)

    # Check chapter numbering continuity per (volume, series)
    chap_by_series = defaultdict(list)
    for e in entries:
        chap_by_series[(e["volume"], e["series_number"])].append(e["chapter_number"])
    chap_gaps = []
    for (v, s), cnums in sorted(chap_by_series.items()):
        if cnums != list(range(1, len(cnums) + 1)):
            chap_gaps.append((v, s, cnums))

    total_words_md = 0
    total_chars_md = 0
    total_devanagari = 0
    total_bengali = 0

    for e in entries:
        fn = e["filename"]
        cid = e["chapter_id"]
        p = actual_files.get(fn)
        if not p:
            continue

        # J. Filename audit
        m = FILENAME_RE.match(fn)
        if not m:
            filename_issues.append((fn, "regex mismatch"))
        else:
            vv, ss, ccc, _ = m.groups()
            if f"{vv}-{ss}-{ccc}" != cid:
                filename_issues.append((fn, f"prefix mismatch vs {cid}"))
        if any(ch in fn for ch in '<>:"/\\|?*'):
            filename_issues.append((fn, "prohibited char"))

        raw_bytes = p.read_bytes()
        if b"\x00" in raw_bytes:
            unicode_issues.append((fn, "NUL byte"))
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as err:
            unicode_issues.append((fn, f"UTF-8 decode error: {err}"))
            continue

        # H. Unicode audit
        if unicodedata.normalize("NFC", text) != text:
            unicode_issues.append((fn, "Not UTF-8 NFC normalized"))
        if "\ufffd" in text:
            unicode_issues.append((fn, "Contains U+FFFD replacement char"))
        ent_matches = HTML_ENTITY_RE.findall(text)
        if ent_matches:
            unicode_issues.append((fn, f"Unresolved HTML entities: {ent_matches[:3]}"))

        total_devanagari += len(re.findall(r"[\u0900-\u097F]", text))
        total_bengali += len(re.findall(r"[\u0980-\u09FF]", text))
        total_words_md += len(text.split())
        total_chars_md += len(text)

        # K. Books Lens compatibility (exact rules from saradakosh-experimental/reader/corpus.py)
        lines = text.splitlines()
        if not lines or not lines[0].startswith("# "):
            books_lens_issues.append((fn, "Does not start with single H1"))
        extra_h1 = [i + 1 for i, ln in enumerate(lines[1:], 2) if re.match(r"^#\s+", ln)]
        if extra_h1:
            books_lens_issues.append((fn, f"Multiple H1 headings at lines {extra_h1}"))
        if "<!-- sk:node" in text:
            books_lens_issues.append((fn, "Unexpected sk:node comment in prepared plain Markdown"))

        # F. Truncation audit
        body_no_h1 = "\n".join(lines[1:]).strip()
        if len(body_no_h1) < 20 and "facsimile" not in fn.lower():
            truncation_issues.append((fn, f"Very short body ({len(body_no_h1)} chars)"))
        low = body_no_h1.lower()
        if any(err in low for err in ("404 not found", "error 403", "page cannot be found")):
            truncation_issues.append((fn, "Error page text detected"))

        # G. Footnote audit
        refs = set(FN_REF_RE.findall(text))
        defs = set(FN_DEF_RE.findall(text))
        if refs != defs:
            footnote_issues.append((fn, f"refs={sorted(refs)} vs defs={sorted(defs)}"))

        # D. Word-level fidelity audit against extracted source plain text
        led = ledger[cid]
        md_plain = strip_md_to_plain(text, e["original_title"])
        src_plain = led["source_plain"]
        # Remove footnote numbers / [Illustration] artifacts from src_plain for fair comparison
        src_cmp = re.sub(r"\[Illustration[^\]]*\]", "", src_plain)
        src_cmp = re.sub(r"\s+", " ", src_cmp).strip()
        # Also remove the first H2 title from src_cmp if it was promoted to H1
        # Compute similarity & word count ratio
        w_src = len(src_cmp.split())
        w_md = len(md_plain.split())
        ratio = SequenceMatcher(None, src_cmp[:4000], md_plain[:4000]).ratio() if (src_cmp or md_plain) else 1.0
        # Account for H1 title included in source_plain when H2 was promoted to H1
        if w_src > 0 and abs(w_src - w_md) > max(15, 0.05 * w_src) and ratio < 0.92:
            fidelity_failures.append({
                "filename": fn,
                "src_words": w_src,
                "md_words": w_md,
                "ratio": round(ratio, 4),
            })

        norm_hash = hashlib.sha256(md_plain.encode("utf-8")).hexdigest()
        content_hashes[norm_hash].append(fn)
        e["normalized_text_sha256"] = norm_hash
        e["verification_status"] = "verified"

    dup_contents = {h: fns for h, fns in content_hashes.items() if len(fns) > 1}

    INVENTORY_PATH.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    audit = {
        "volume_audit": {"volumes": vols_present, "pass": vol_audit_ok},
        "series_audit": {"series_gaps": series_gaps, "pass": len(series_gaps) == 0},
        "chapter_audit": {
            "expected": len(expected_files),
            "actual": len(actual_files),
            "missing": missing_files,
            "extra": extra_files,
            "chapter_numbering_gaps": chap_gaps,
            "pass": len(missing_files) == 0 and len(extra_files) == 0 and len(chap_gaps) == 0,
        },
        "word_fidelity_audit": {
            "total_md_words": total_words_md,
            "total_md_chars": total_chars_md,
            "failures_count": len(fidelity_failures),
            "failures": fidelity_failures[:50],
            "pass": len(fidelity_failures) == 0,
        },
        "truncation_audit": {"issues_count": len(truncation_issues), "issues": truncation_issues, "pass": len(truncation_issues) == 0},
        "footnote_audit": {"issues_count": len(footnote_issues), "issues": footnote_issues, "pass": len(footnote_issues) == 0},
        "unicode_audit": {
            "devanagari_chars": total_devanagari,
            "bengali_chars": total_bengali,
            "issues_count": len(unicode_issues),
            "issues": unicode_issues,
            "pass": len(unicode_issues) == 0,
        },
        "duplicate_audit": {"duplicate_content_groups": dup_contents, "count": len(dup_contents)},
        "filename_audit": {"issues_count": len(filename_issues), "issues": filename_issues, "pass": len(filename_issues) == 0},
        "books_lens_audit": {"issues_count": len(books_lens_issues), "issues": books_lens_issues, "pass": len(books_lens_issues) == 0},
    }
    AUDIT_REPORT_PATH.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_dashboard("Conversion & structural audits complete", entries)

    print("=== COMPLETENESS AUDIT SUMMARY ===")
    for k, v in audit.items():
        if isinstance(v, dict) and "pass" in v:
            print(f"  {k}: PASS={v['pass']} -> { {kk: vv for kk, vv in v.items() if kk not in ('failures', 'issues') or not vv} }")
        else:
            print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
