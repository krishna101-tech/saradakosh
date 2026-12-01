#!/usr/bin/env python3
"""Construct and cross-check the complete 9-volume bibliographic inventory for
The Complete Works of Swami Vivekananda (Mayavati Memorial Edition).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
import openpyxl

WORK_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = WORK_ROOT / "cache"
MANIFESTS_DIR = WORK_ROOT / "manifests"
MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

RV_BASE = "https://www.ramakrishnavivekananda.info/vivekananda/"

VOLUME_TITLES = {
    1: "Volume I",
    2: "Volume II",
    3: "Volume III",
    4: "Volume IV",
    5: "Volume V",
    6: "Volume VI",
    7: "Volume VII",
    8: "Volume VIII",
    9: "Volume IX",
}

# Canonical editorial frontmatter units from Advaita Ashrama Mayavati Memorial Edition
# (verified against advaita_2020.epub; Introduction in Vol 1 also present on RV).
FRONTMATTER_UNITS = {
    1: [
        ("Publisher's Note", "epub", "PUBLISHER'S NOTE"),
        ("Preface to the Eleventh Edition", "epub", "PREFACE TO THE ELEVENTH EDITION"),
        ("Preface to the Ninth Edition", "epub", "PREFACE TO THE NINTH EDITION"),
        ("Preface to the First Edition", "epub", "PREFACE TO THE FIRST EDITION"),
        ("Introduction", "rv", RV_BASE + "introduction.htm"),
    ],
    2: [
        ("Preface to the Tenth Edition", "epub", "PREFACE TO THE TENTH EDITION"),
    ],
    3: [
        ("Preface to the Ninth Edition", "epub", "PREFACE TO THE NINTH EDITION"),
        ("Preface to the Eighth Edition", "epub", "PREFACE TO THE EIGHTH EDITION"),
    ],
    4: [],
    5: [
        ("Preface to the Tenth Edition", "epub", "PREFACE TO THE TENTH EDITION"),
        ("Preface to the Eighth Edition", "epub", "PREFACE TO THE EIGHTH EDITION"),
        ("Preface to the Seventh Edition", "epub", "PREFACE TO THE SEVENTH EDITION"),
    ],
    6: [
        ("Preface to the Seventh Edition", "epub", "PREFACE TO THE SEVENTH EDITION"),
        ("Preface to the Sixth Edition", "epub", "PREFACE TO THE SIXTH EDITION"),
    ],
    7: [
        ("Preface to the Eighth Edition", "epub", "PREFACE TO THE EIGHTH EDITION"),
        ("Preface to the Sixth Edition", "epub", "PREFACE TO THE SIXTH EDITION"),
        ("Preface to the Fifth Edition", "epub", "PREFACE TO THE FIFTH EDITION"),
        ("Preface to the First Edition", "epub", "PREFACE TO THE FIRST EDITION"),
    ],
    8: [
        ("From the Preface to the First Edition", "epub", "FROM THE PREFACE TO THE FIRST EDITION"),
        ("Preface to the Third Edition", "epub", "PREFACE TO THE THIRD EDITION"),
    ],
    9: [
        ("Preface", "epub", "PREFACE"),
        ("Acknowledgement and Abbreviation", "epub", "ACKNOWLEDGEMENT AND ABBREVIATION"),
    ],
}

# 15 canonical Conversations and Interviews in Vol 9 (split from single RV HTML page
# matching Mayavati Memorial Edition Vol 9 TOC 9.5.1 - 9.5.15).
VOL9_CONVERSATIONS = [
    "First Meeting with Madame Emma Calve",
    "First Meeting with John D. Rockefeller",
    "A Dusky Philosopher from India",
    '"We Are Hypnotized into Weakness by Our Surroundings"',
    "Marriage",
    "Line of Demarcation",
    "God Is!",
    "Renunciation",
    "Shri Ramakrishna's Disciple",
    "The Master's Divine Incarnation",
    "A Private Admission",
    "A Greeting",
    '"This World Is a Circus Ring"',
    "On Kali",
    "Training under Shri Ramakrishna",
]

APPENDIX_I_YEARS = [f"{RV_BASE}appendices/letters/{y}.htm" for y in range(1888, 1903)]
APPENDIX_II_ADDR = [
    f"{RV_BASE}appendices/letters/{p}.htm"
    for p in ("1a_c", "2d_h", "3i_l", "4m_r", "5s_")
]


def sanitize_filename_part(title: str) -> str:
    """Apply minimum necessary substitutions for Windows-prohibited characters."""
    s = unicodedata.normalize("NFC", title).strip()
    # Replace Windows forbidden chars: < > : " / \ | ? *
    s = s.replace(":", " -")
    s = s.replace("/", "-")
    s = s.replace("\\", "-")
    s = s.replace('"', "'")
    s = s.replace("?", "")
    s = s.replace("*", "")
    s = s.replace("|", "-")
    s = s.replace("<", "(").replace(">", ")")
    # Clean trailing em-dashes or dots that could cause Windows path issues
    s = re.sub(r"\s+", " ", s).strip()
    s = s.rstrip(" .")
    if len(s) > 140:
        s = s[:140].rstrip(" .-")
    return s


def parse_master_vol7_missing() -> tuple[str, list[tuple[str, str]]]:
    """Recover pns_xxxi and the 16 Notes of Class Talks and Lectures from master_index.htm."""
    m_html = (CACHE_DIR / "master_index.htm").read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(m_html, "html.parser")
    pns_31 = None
    notes_items: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0]
        title = " ".join(a.get_text().split())
        if href.endswith("priya_nath_sinha/pns_xxxi.htm"):
            pns_31 = (title, RV_BASE + href)
        elif "volume_7/notes_of_class_talks_and_lectures/" in href:
            notes_items.append((title, RV_BASE + href))
    assert pns_31 is not None, "Missing pns_xxxi.htm in master_index.htm"
    assert len(notes_items) == 16, f"Expected 16 items in Vol 7 notes, got {len(notes_items)}"
    return pns_31[1], notes_items


def build_inventory() -> list[dict]:
    rv_tree = json.loads((CACHE_DIR / "rv_toc_tree.json").read_text(encoding="utf-8"))
    pns_31_url, vol7_notes = parse_master_vol7_missing()

    entries: list[dict] = []

    for v in range(1, 10):
        series_idx = 0

        # 1. Editorial Frontmatter (if any for this volume)
        fm_units = FRONTMATTER_UNITS[v]
        if fm_units:
            series_idx += 1
            fm_series_title = "Editorial Frontmatter"
            for ch_idx, (title, src_type, src_ref) in enumerate(fm_units, 1):
                cid = f"{v:02d}-{series_idx:02d}-{ch_idx:03d}"
                safe_title = sanitize_filename_part(title)
                entries.append({
                    "chapter_id": cid,
                    "volume": v,
                    "volume_title": VOLUME_TITLES[v],
                    "series_number": series_idx,
                    "series_title": fm_series_title,
                    "chapter_number": ch_idx,
                    "original_title": title,
                    "subseries_title": None,
                    "filename": f"{cid} {safe_title}.md",
                    "source_type": src_type,
                    "source_urls": [src_ref] if src_type == "rv" else [],
                    "epub_marker": src_ref if src_type == "epub" else None,
                    "split_index": None,
                    "retrieval_status": "epub_pending" if src_type == "epub" else "pending",
                    "conversion_status": "pending",
                    "verification_status": "pending",
                    "canonical_verification_status": "pending",
                })

        # 2. Body Series from RV TOC Tree (with exact Vol 7, Vol 9 expansions)
        for s in rv_tree[str(v)]:
            series_idx += 1
            s_title = s["series"]
            raw_items: list[tuple[str, str | None, list[str], int | None, str | None]] = []
            # tuple: (title, subseries, urls, split_idx, split_marker)

            if v == 7 and s_title == "Conversations and Dialogues":
                for it in s["items"]:
                    if "chapters" in it:
                        sub = it["subseries"]
                        for ct, cu in it["chapters"]:
                            raw_items.append((f"{ct} (From the Diary of a Disciple)", sub, [cu], None, None))
                    else:
                        if it["url"].endswith("pns_xxx.htm"):
                            raw_items.append(("XXX (Shri Priya Nath Sinha)", "Shri Priya Nath Sinha", [it["url"]], None, None))
                            raw_items.append(("XXXI (Shri Priya Nath Sinha)", "Shri Priya Nath Sinha", [pns_31_url], None, None))
                        else:
                            raw_items.append((it["title"], None, [it["url"]], None, None))
            elif v == 7 and s_title == "Notes of Class Talks and Lectures":
                for nt, nu in vol7_notes:
                    sub = "Notes of Class Talks" if "/notes_of_class_talks/" in nu else "Notes of Lectures"
                    raw_items.append((nt, sub, [nu], None, None))
            elif v == 8 and s_title == "Lectures and Discourses":
                for it in s["items"]:
                    if "chapters" in it:
                        sub = it["subseries"]
                        for ct, cu in it["chapters"]:
                            raw_items.append((f"{sub} - {ct}", sub, [cu], None, None))
                    else:
                        raw_items.append((it["title"], None, [it["url"]], None, None))
            elif v == 9 and s_title == "Conversations and Interviews":
                src_u = s["items"][0]["url"]
                for idx_c, c_title in enumerate(VOL9_CONVERSATIONS):
                    raw_items.append((c_title, None, [src_u], idx_c, c_title))
            else:
                for it in s["items"]:
                    if "chapters" in it:
                        sub = it["subseries"]
                        for ct, cu in it["chapters"]:
                            raw_items.append((ct, sub, [cu], None, None))
                    else:
                        raw_items.append((it["title"], None, [it["url"]], None, None))

            for ch_idx, (title, subseries, urls, split_idx, split_marker) in enumerate(raw_items, 1):
                cid = f"{v:02d}-{series_idx:02d}-{ch_idx:03d}"
                safe_title = sanitize_filename_part(title)
                entries.append({
                    "chapter_id": cid,
                    "volume": v,
                    "volume_title": VOLUME_TITLES[v],
                    "series_number": series_idx,
                    "series_title": s_title,
                    "chapter_number": ch_idx,
                    "original_title": title,
                    "subseries_title": subseries,
                    "filename": f"{cid} {safe_title}.md",
                    "source_type": "rv_split" if split_idx is not None else "rv",
                    "source_urls": urls,
                    "epub_marker": None,
                    "split_index": split_idx,
                    "retrieval_status": "pending",
                    "conversion_status": "pending",
                    "verification_status": "pending",
                    "canonical_verification_status": "pending",
                })

        # 3. Volume 9 Appendices (Appendices I, II, III of the canonical Mayavati Vol 9)
        if v == 9:
            series_idx += 1
            app_series_title = "Appendices"
            appendices = [
                ("Appendix I - Chronological Index to Letters (Volumes I-IX)", "rv", APPENDIX_I_YEARS, None),
                ("Appendix II - Addressee-wise Index to Letters (Volumes I-IX)", "rv", APPENDIX_II_ADDR, None),
                ("Appendix III - Index to the Sources of Swami Vivekananda's Letters in Vol. 9", "epub", [], "INDEX TO THE SOURCES OF SWAMI VIVEKANANDA'S LETTERS IN VOL. 9"),
            ]
            for ch_idx, (title, src_type, urls, epub_m) in enumerate(appendices, 1):
                cid = f"{v:02d}-{series_idx:02d}-{ch_idx:03d}"
                safe_title = sanitize_filename_part(title)
                entries.append({
                    "chapter_id": cid,
                    "volume": v,
                    "volume_title": VOLUME_TITLES[v],
                    "series_number": series_idx,
                    "series_title": app_series_title,
                    "chapter_number": ch_idx,
                    "original_title": title,
                    "subseries_title": None,
                    "filename": f"{cid} {safe_title}.md",
                    "source_type": src_type,
                    "source_urls": urls,
                    "epub_marker": epub_m,
                    "split_index": None,
                    "retrieval_status": "epub_pending" if src_type == "epub" else "pending",
                    "conversion_status": "pending",
                    "verification_status": "pending",
                    "canonical_verification_status": "pending",
                })

    # Verify uniqueness of chapter_ids and filenames
    cids = [e["chapter_id"] for e in entries]
    fns = [e["filename"] for e in entries]
    assert len(cids) == len(set(cids)), "Duplicate chapter_id detected!"
    assert len(fns) == len(set(fns)), f"Duplicate filename detected: {[f for f in fns if fns.count(f) > 1]}"

    out_path = MANIFESTS_DIR / "cw_inventory.json"
    out_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Summary by volume
    print(f"Total canonical units in inventory: {len(entries)}")
    for v in range(1, 10):
        ve = [e for e in entries if e["volume"] == v]
        ser = sorted({(e["series_number"], e["series_title"]) for e in ve})
        print(f"  Vol {v}: {len(ser)} series, {len(ve)} units")
    return entries


if __name__ == "__main__":
    entries = build_inventory()
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from dashboard import write_dashboard
    write_dashboard("Inventory built & cross-checked", entries)
