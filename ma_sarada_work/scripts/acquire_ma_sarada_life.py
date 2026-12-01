#!/usr/bin/env python3
"""Acquire and convert Swami Gambhirananda's 'শ্রীমা সারদা দেবী' (Ma Sarada Life)
from cached RKMVU HTML into chapter-wise UTF-8 NFC Markdown files and an
acquisition manifest, preserving original Bengali text without OCR or silent
reconstruction.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from bs4 import BeautifulSoup, Tag

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
SOURCE_HTML = WORK_ROOT / "sources" / "rkmvu_sarada.html"
STAGE_DIR = WORK_ROOT / "stage_life"
MANIFEST_PATH = WORK_ROOT / "manifests" / "ma_sarada_life_manifest.json"

SOURCE_URL = "https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html"
SOURCE_EDITION = "9th Edition (Chaitra 1410 BS / 2004 CE, Udbodhan Karyalaya; RKMVU AI-assisted HTML)"

CHAPTER_SPECS = [
    ("fm-1", "00-1", "গ্রন্থকারের নিবেদন", "00-1 Granthakarer Nibedan.md", "frontmatter"),
    ("fm-2", "00-2", "প্রকাশকের নিবেদন", "00-2 Prakasaker Nibedan.md", "frontmatter"),
    ("fm-3", "00-3", "নবম সংস্করণের নিবেদন", "00-3 Nabam Sanskaraner Nibedan.md", "frontmatter"),
    ("ch-1", "01", "অবতরণিকা", "01 Abataranika.md", "chapter"),
    ("ch-2", "02", "শক্তিপীঠ", "02 Shaktipith.md", "chapter"),
    ("ch-3", "03", "আবির্ভাব", "03 Abirbhava.md", "chapter"),
    ("ch-4", "04", "বধূ", "04 Badhu.md", "chapter"),
    ("ch-5", "05", "দেবীর বোধন", "05 Debir Bodhan.md", "chapter"),
    ("ch-6", "06", "দৈবাধীনা", "06 Daibadhina.md", "chapter"),
    ("ch-7", "07", "আলোছায়ায়", "07 Alochhayay.md", "chapter"),
    ("ch-8", "08", "বিন্দুবাসিনী", "08 Bindubasini.md", "chapter"),
    ("ch-9", "09", "প্রাণের টান", "09 Praner Tan.md", "chapter"),
    ("ch-10", "10", "নীরব সাধনা", "10 Nirab Sadhana.md", "chapter"),
    ("ch-11", "11", "ভারসমর্পণ", "11 Bharsamarpan.md", "chapter"),
    ("ch-12", "12", "চিরসীমন্তিনী", "12 Chirasimantini.md", "chapter"),
    ("ch-13", "13", "স্বামীর ভিটা", "13 Swamir Bhita.md", "chapter"),
    ("ch-14", "14", "ভক্তসঙ্গে", "14 Bhaktasange.md", "chapter"),
    ("ch-15", "15", "মায়ের ভারী", "15 Mayer Bhari.md", "chapter"),
    ("ch-16", "16", "মায়াস্বীকার", "16 Mayaswikar.md", "chapter"),
    ("ch-17", "17", "স্বজনবিয়োগ", "17 Swajanbiyog.md", "chapter"),
    ("ch-18", "18", "গিরিশচন্দ্র ঘোষ", "18 Girishchandra Ghosh.md", "chapter"),
    ("ch-19", "19", "স্বামী সারদানন্দ", "19 Swami Saradananda.md", "chapter"),
    ("ch-20", "20", "দাক্ষিণাত্যে", "20 Dakshinatye.md", "chapter"),
    ("ch-21", "21", "দৃষ্টিকোণ", "21 Drishtikon.md", "chapter"),
    ("ch-22", "22", "বেলুড় ও কাশী", "22 Belur O Kashi.md", "chapter"),
    ("ch-23", "23", "পল্লিগ্রামে", "23 Palligrame.md", "chapter"),
    ("ch-24", "24", "রাধু", "24 Radhu.md", "chapter"),
    ("ch-25", "25", "গৃহিণী", "25 Grihini.md", "chapter"),
    ("ch-26", "26", "সঙ্ঘমাতা", "26 Sanghamata.md", "chapter"),
    ("ch-27", "27", "ভক্তজননী", "27 Bhaktajanani.md", "chapter"),
    ("ch-28", "28", "জ্ঞানদায়িনী", "28 Jnanadayini.md", "chapter"),
    ("ch-29", "29", "দেবী", "29 Debi.md", "chapter"),
    ("ch-30", "30", "শ্রীমা ও ঠাকুর", "30 Srima O Thakur.md", "chapter"),
    ("ch-31", "31", "মানবী", "31 Manabi.md", "chapter"),
    ("ch-32", "32", "লীলাসংবরণ", "32 Lilasambaran.md", "chapter"),
    ("ap-1", "33", "পরিশিষ্ট — ঘটনা-পঞ্জিকা", "33 Parisishta Ghatana-Panjika.md", "appendix"),
    ("ap-2", "34", "পরিশিষ্ট (পরিচয়-পত্রিকা)", "34 Parisishta Parichay-Patrika.md", "appendix"),
]

SPEC_BY_ID = {s[0]: s for s in CHAPTER_SPECS}

KNOWN_TEXTUAL_ISSUES = {
    "00-1": ["Source AI-OCR defect in fm-1: 'বাঞ্ছেনিপুণ্য' (printed edition: 'বাঙ্‌নৈপুণ্য'); trailing page-number artifact '(8)' (for '(৪)') at container 0 end."],
    "00-3": ["Source AI-OCR/editorial anomaly in fm-3: spurious 'চৈত্র ১৩০১' precedes 'চৈত্র, ১৪১০'; 'সংস্কৃত' vs 'সংস্করিত'."],
    "02": ["Page 9 footnote '১ ১৯২৩ খ্রিস্টাব্দের ১৯ এপ্রিল...' is embedded inline in body paragraph in RKMVU HTML."],
    "03": ["Source footer block (p. 14) carries trailing '২' alongside footnote '১ ইঁহাদের বংশতালিকা পরিশিষ্টে প্রদত্ত হইল।'."],
    "05": ["Page 45 (container 48) body/footnote collision: body paragraph ends 'তাই পুত্রগণ ১ ‘লীলাপ্রসঙ্গ—' while footnote begins with stray body fragment 'বন্দোবস্ত করা সম্ভব ছিল না। তাই'."],
    "06": ["Page 47 (container 50) body/footnote collision: body ends 'শ্রীশ্রীঠাকুরের সিংহবাহিনী' while footnote begins '(২৭ ফেব্রুয়ারি, ১৮৭৬) শ্রীশ্রী'."],
    "09": ["Page 77 (container 80) body/footnote collision: footnote begins with stray body words 'পারেন? ঠাকুরের প্রিয় ভক্তগণ তাহার'."],
    "11": ["Page 93 (container 96) body/footnote collision: body ends 'যে বিষ ১ শ্রীযক্ষা দেবী থাকতেন। পরনে পারতেন।' and footnote starts with stray 'মহাশক্তি! জয় মা!! জয় মা!! জয় শক্তিময়ী মা!!'."],
    "19": ["Page 180 (container 183) duplicate footnote text appears at end of body paragraph and in .footnote div."],
    "21": ["Page 201 (container 204) body/footnote collision: body ends with garbled duplicate '১ রাধুর বৈধব্য খণ্ডিত হইলেও তাহার পর শ্রীমৎশ্রীমাতা পরে দেখিব।' alongside clean .footnote div."],
    "27": ["Page 303 (container 306) body/footnote collision: scrambled lines around 'ম্যাকলাউড যখন ঠাকুরঘরে প্রণাম' and footnote 1."],
    "33": ["Chronology table OCR defects from RKMVU source: '২৪ জ্যৈষ্ঠ, ১৮৭৯' (printed '১২৭৯'), 'সিংহবাহিনী-মন্দিরে হত্যা' ('হত্যে'), 'শাওড়ির গঙ্গাপ্রাপ্তি' ('শাশুড়ীর'), 'ঘটনা ব্রিস্টাব বঙ্গাব্দ' ('খ্রিস্টাব্দ'), and merged/shifted rows."],
    "34": ["INCOMPLETE/TRUNCATED SOURCE: stops mid-sentence at p. 401 inside '(১) ভানুপিসি' ('...আর ভানুপিসি জড়সড় হইয়া যাইতেন; তখন ঠাকুর'). Missing pp. 401–424: remainder of ভানুপিসি (pp. 401–404), (২) মৃগেন্দ্রের মা (p. 405), গ্রন্থের উপাদান (p. 406), শ্রীমায়ের জন্মকুণ্ডলী (p. 407), শ্রীমায়ের পিতৃকুলের বংশতালিকা (p. 408), and নির্ঘণ্ট/Index (pp. 409–424)."],
}


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def clean_ws(s: str) -> str:
    return nfc(re.sub(r"\s+", " ", s.replace("\u00a0", " "))).strip()


def ends_sentence(text: str) -> bool:
    t = text.rstrip()
    if not t:
        return True
    if t.endswith(("।", "॥", "?", "!", "”", "’", ":", "—", ")", "]", "…", "।'", "।”", "।’")):
        return True
    # Trailing footnote digit or punctuation
    if re.search(r"[।?!॥”’\)\]]\s*[০-৯0-9]*$", t):
        return True
    return False


def table_to_md(table_div: Tag) -> str:
    # RKMVU .table may contain div.tr / table / p rows; extract structured rows cleanly
    tbl = table_div.find("table")
    rows = []
    if tbl:
        for tr in tbl.find_all("tr"):
            cells = [clean_ws(td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            if any(cells):
                rows.append(cells)
    else:
        for rdiv in table_div.find_all("div", recursive=False):
            cells = [clean_ws(c.get_text(" ", strip=True)) for c in rdiv.find_all(["div", "p", "span"], recursive=False)]
            if not cells:
                txt = clean_ws(rdiv.get_text(" ", strip=True))
                if txt:
                    cells = [txt]
            if any(cells):
                rows.append(cells)
    if not rows:
        txt = clean_ws(table_div.get_text(" | ", strip=True))
        return txt
    max_cols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]
    lines = ["| " + " | ".join(c.replace("|", "\\|") for c in norm_rows[0]) + " |"]
    lines.append("| " + " | ".join("---" for _ in range(max_cols)) + " |")
    for r in norm_rows[1:]:
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
    return "\n".join(lines)


def is_noise_footer(txt: str) -> bool:
    if not txt:
        return True
    if txt in {"২১", "২২", "[No text detected]"}:
        return True
    return False


def main() -> None:
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Clear prior files in stage_life cleanly
    for old in STAGE_DIR.glob("*.md"):
        old.unlink()

    html_bytes = SOURCE_HTML.read_bytes()
    source_sha256 = hashlib.sha256(html_bytes).hexdigest()
    soup = BeautifulSoup(html_bytes.decode("utf-8"), "html.parser")
    pages = soup.select(".page-body-container")

    # Skip container[2] and container[3] (TOC navigation / printed TOC table)
    # Process container[0], container[1], and containers[4..end]
    units_blocks = {s[0]: [] for s in CHAPTER_SPECS}
    units_pages = {s[0]: [] for s in CHAPTER_SPECS}
    current_id: Optional[str] = None
    page_join_count = 0

    for pg_idx, pg in enumerate(pages):
        if pg_idx in (2, 3):
            continue
        printed_page_num = pg_idx - 3 if pg_idx >= 4 else 0

        # Track whether this page starts mid-paragraph from previous page
        first_para_on_page = True

        for child in pg.children:
            if not isinstance(child, Tag):
                continue
            cls = set(child.get("class", []))

            # Check if this element starts a new unit
            cid = child.get("id")
            if not cid:
                anchor = child.find(id=re.compile(r"^(fm-\d+|ch-\d+|ap-\d+)$"))
                if anchor:
                    cid = anchor.get("id")

            if cid in SPEC_BY_ID:
                current_id = cid
                first_para_on_page = False
                if printed_page_num and printed_page_num not in units_pages[current_id]:
                    units_pages[current_id].append(printed_page_num)
                # If this element itself is the heading matching the unit title, skip emitting duplicate H1
                htxt = clean_ws(child.get_text(" ", strip=True))
                spec_title = SPEC_BY_ID[current_id][2]
                if child.name in ("h1", "h2", "h3") and (
                    htxt == spec_title or htxt == "পরিশিষ্ট" or current_id in ("fm-1", "fm-2", "fm-3", "ap-1", "ap-2")
                ):
                    if current_id == "fm-3" and htxt != spec_title:
                        # fm-3 has inline heading + text? No, inspect showed h2#fm-3 was 'নবম সংস্করণের নিবেদন'
                        pass
                    continue

            if current_id is None:
                continue

            if printed_page_num and printed_page_num not in units_pages[current_id]:
                units_pages[current_id].append(printed_page_num)

            # Skip navigation/page-number/noise elements
            if "page-number" in cls or "sidebar" in cls or "figure" in cls or child.name in ("figure", "figcaption", "details"):
                continue

            if "centered-block" in cls:
                # Only keep genuine .footer footnotes inside centered-block
                ftr = child.select_one(".footer")
                if ftr:
                    ftxt = clean_ws(ftr.get_text(" ", strip=True))
                    if not is_noise_footer(ftxt):
                        # Strip trailing isolated stray page digit '২' on pg 17
                        ftxt_clean = re.sub(r"\s+২$", "", ftxt) if pg_idx == 17 else ftxt
                        units_blocks[current_id].append(("footnote", ftxt_clean))
                continue

            if "footnote" in cls:
                ftxt = clean_ws(child.get_text(" ", strip=True))
                if ftxt:
                    units_blocks[current_id].append(("footnote", ftxt))
                continue

            if "table" in cls:
                md_tbl = table_to_md(child)
                if md_tbl:
                    units_blocks[current_id].append(("block", md_tbl))
                first_para_on_page = False
                continue

            if "multi-column-row" in cls:
                row_txt = clean_ws(child.get_text(" ", strip=True))
                if not row_txt:
                    continue
                # Skip running header in multi-column-row on p.397
                if row_txt == "পরিশিষ্ট ৩৯৭":
                    continue
                cols = [clean_ws(c.get_text(" ", strip=True)) for c in child.find_all(recursive=False) if clean_ws(c.get_text(" ", strip=True))]
                if current_id == "ap-1" and len(cols) >= 2:
                    # Table continuation row for ঘটনা-পঞ্জিকা
                    row_md = "| " + " | ".join(c.replace("|", "\\|") for c in cols) + " |"
                    # Append to preceding table if any
                    if units_blocks[current_id] and units_blocks[current_id][-1][0] == "block" and units_blocks[current_id][-1][1].startswith("|"):
                        prev_tbl = units_blocks[current_id][-1][1]
                        units_blocks[current_id][-1] = ("block", prev_tbl + "\n" + row_md)
                    else:
                        units_blocks[current_id].append(("block", row_md))
                elif len(cols) == 2:
                    units_blocks[current_id].append(("block", f"**{cols[0]}** — {cols[1]}"))
                else:
                    units_blocks[current_id].append(("block", row_txt))
                first_para_on_page = False
                continue

            if child.name in ("h2", "h3", "h4"):
                htxt = clean_ws(child.get_text(" ", strip=True))
                # Skip Disclaimer heading & book cover H1/H2 in container[0]
                if htxt in {"Disclaimer", "শ্রীমা সারদা দেবী", "স্বামী গম্ভীরানন্দ", "পরিশিষ্ট"}:
                    continue
                if htxt:
                    units_blocks[current_id].append(("heading", htxt))
                first_para_on_page = False
                continue

            if child.name == "p" and "paragraph" in cls:
                ptxt = clean_ws(child.get_text(" ", strip=True))
                if not ptxt:
                    continue
                # Skip Disclaimer body in container[0]
                if "This HTML file has been generated with the assistance of AI" in ptxt or "The printed edition remains the authoritative source" in ptxt:
                    continue
                # Skip duplicate subheading paragraph 'ঘটনা-পঞ্জিকা' if already in unit title, or keep as H2
                if current_id == "ap-1" and ptxt == "ঘটনা-পঞ্জিকা":
                    continue
                if current_id == "ap-2" and ptxt == "(১) ভানুপিসি":
                    units_blocks[current_id].append(("heading", ptxt))
                    first_para_on_page = False
                    continue

                # Reconstruct paragraphs interrupted across page boundaries
                if first_para_on_page and units_blocks[current_id]:
                    last_kind, last_val = units_blocks[current_id][-1]
                    if last_kind == "para" and not ends_sentence(last_val):
                        units_blocks[current_id][-1] = ("para", last_val + " " + ptxt)
                        page_join_count += 1
                        first_para_on_page = False
                        continue

                units_blocks[current_id].append(("para", ptxt))
                first_para_on_page = False

    manifest_entries = []
    total_words = 0
    total_chars = 0
    total_footnotes = 0

    for uid, ch_num, bn_title, filename, kind in CHAPTER_SPECS:
        blocks = units_blocks[uid]
        paras_and_blocks = []
        footnotes = []

        for bkind, bval in blocks:
            if bkind == "footnote":
                footnotes.append(bval)
            elif bkind == "heading":
                paras_and_blocks.append(f"## {bval}")
            else:
                paras_and_blocks.append(bval)

        lines = [f"# {nfc(bn_title)}", ""]
        for item in paras_and_blocks:
            lines.append(item)
            lines.append("")

        if footnotes:
            lines.append("---")
            lines.append("")
            for fn_idx, fn_text in enumerate(footnotes, 1):
                lines.append(f"[^{fn_idx}]: {fn_text}")
                lines.append("")
            total_footnotes += len(footnotes)

        md_text = nfc("\n".join(lines).rstrip() + "\n")
        raw_bytes = md_text.encode("utf-8")
        out_path = STAGE_DIR / filename
        out_path.write_bytes(raw_bytes)

        sha = hashlib.sha256(raw_bytes).hexdigest()
        w_cnt = len(md_text.split())
        c_cnt = len(md_text)
        bn_cnt = len(re.findall(r"[\u0980-\u09FF]", md_text))
        total_words += w_cnt
        total_chars += c_cnt

        pgs = units_pages[uid]
        pg_range = f"pp. {min(pgs)}-{max(pgs)}" if pgs else "frontmatter"
        issues = KNOWN_TEXTUAL_ISSUES.get(ch_num, [])
        status = "provisional_partial_truncated" if ch_num == "34" else ("provisional_with_source_defects" if issues else "provisional_clean_rkmvu")

        manifest_entries.append({
            "chapter_number": ch_num,
            "kind": kind,
            "original_bengali_title": nfc(bn_title),
            "romanized_filename": filename,
            "source_url": SOURCE_URL,
            "source_edition": SOURCE_EDITION,
            "source_page_range": pg_range,
            "word_count": w_cnt,
            "char_count": c_cnt,
            "bengali_char_count": bn_cnt,
            "footnote_count": len(footnotes),
            "sha256": sha,
            "ocr_status": "none_used_rkmvu_ai_html",
            "verification_status": status,
            "outstanding_textual_uncertainties": issues,
        })

    manifest = {
        "book": "Ma Sarada Life",
        "original_title": "শ্রীমা সারদা দেবী",
        "author": "Swami Gambhirananda",
        "publisher": "Udbodhan Karyalaya",
        "source_url": SOURCE_URL,
        "source_html_sha256": source_sha256,
        "source_edition": SOURCE_EDITION,
        "filename_convention": "NN Romanized Bengali Chapter Title.md (00-1..00-3 for introductory units; 01..32 for main chapters; 33..34 for appendices)",
        "total_files": len(manifest_entries),
        "total_words": total_words,
        "total_chars": total_chars,
        "total_footnotes": total_footnotes,
        "cross_page_paragraph_joins": page_join_count,
        "provisional_authorization_note": "Authorized provisional acquisition from RKMVU AI-assisted HTML; missing pp. 401-424 and source defects recorded without silent reconstruction.",
        "chapters": manifest_entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Ma Sarada Life: {len(manifest_entries)} files, {total_words} words, {total_footnotes} footnotes, {page_join_count} page joins.")


if __name__ == "__main__":
    main()
