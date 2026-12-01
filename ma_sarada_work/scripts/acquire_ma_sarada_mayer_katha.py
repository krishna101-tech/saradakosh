#!/usr/bin/env python3
"""Acquire and convert 'শ্রীশ্রীমায়ের কথা (অখণ্ড)' (Ma Sarada Mayer Katha)
from cached RKMVU HTML into chapter-wise UTF-8 NFC Markdown files (both Parts
preserved in a flat folder) and an acquisition manifest, without OCR or silent
reconstruction.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup, Tag

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
SOURCE_HTML = WORK_ROOT / "sources" / "rkmvu_mayer_katha.html"
STAGE_DIR = WORK_ROOT / "stage_mayer_katha"
MANIFEST_PATH = WORK_ROOT / "manifests" / "ma_sarada_mayer_katha_manifest.json"

SOURCE_URL = "https://cs.rkmvu.ac.in/~tamal/sarada/mayer_katha.html"
SOURCE_EDITION = "Bengali Akhanda Edition (Parts 1 & 2, Udbodhan Karyalaya; RKMVU AI-assisted HTML)"

CHAPTER_SPECS = [
    # (anchor_id, part, ch_num, bn_title, romanized_filename, kind)
    ("fm-1", 1, "1-00-1", "প্রকাশকের নিবেদন", "1-00-1 Prakasaker Nibedan.md", "frontmatter"),
    ("fm-3", 1, "1-00-2", "পরিচয়", "1-00-2 Parichay.md", "frontmatter"),
    ("fm-4", 1, "1-00-3", "সারদামণি দেবী", "1-00-3 Saradamani Debi.md", "frontmatter"),
    ("sec-1", 1, "1-01", "১। সরযূবালা", "1-01 Sarayubala.md", "chapter"),
    ("sec-2", 1, "1-02", "২। শ্রীশচন্দ্র ঘটক", "1-02 Srishchandra Ghatak.md", "chapter"),
    ("sec-3", 1, "1-03", "৩। শ্রীপ্রফুল্লকুমার গাঙ্গুলী", "1-03 Praphullakumar Ganguli.md", "chapter"),
    ("sec-4", 1, "1-04", "৪। অজ্ঞাত", "1-04 Ajnata (Chaturtha).md", "chapter"),
    ("sec-5", 1, "1-05", "৫। শ্রীইন্দুভূষণ সেনগুপ্ত", "1-05 Indubhushan Sengupta.md", "chapter"),
    ("sec-6", 1, "1-06", "৬। অজ্ঞাত", "1-06 Ajnata (Shashtho).md", "chapter"),
    ("sec-7", 1, "1-07", "৭। শ্রীসুরেন্দ্রনাথ সরকার", "1-07 Surendranath Sarkar.md", "chapter"),
    ("sec-8", 1, "1-08", "৮। অজ্ঞাত", "1-08 Ajnata (Ashtam).md", "chapter"),
    ("sec-9", 1, "1-09", "৯। ব্রঃ অশোককৃষ্ণ", "1-09 Brahmachari Ashokkrishna.md", "chapter"),
    ("sec-10", 1, "1-10", "১০। অজ্ঞাত", "1-10 Ajnata (Dasham).md", "chapter"),
    ("sec-11", 1, "1-11", "১১। শ্রীপ্রবোধ ও শ্রীমণীন্দ্র", "1-11 Prabodh O Manindra.md", "chapter"),
    ("sec-12", 1, "1-12", "১২। পূজনীয়া যোগেন-মা", "1-12 Pujaniya Jogen-Ma.md", "chapter"),
    ("sec-13", 1, "1-13", "১৩। স্বামী শান্তানন্দ", "1-13 Swami Shantananda.md", "chapter"),
    ("p2-1", 2, "2-00-1", "দ্বিতীয় ভাগ — প্রথম সংস্করণের প্রকাশকের নিবেদন", "2-00-1 Prakasaker Nibedan.md", "frontmatter"),
    ("p2-2", 2, "2-00-2", "চতুর্থ সংস্করণের নিবেদন", "2-00-2 Chaturtha Sanskaraner Nibedan.md", "frontmatter"),
    ("p2-3", 2, "2-01", "শ্রীশ্রীমায়ের জীবনী", "2-01 Sri Sri Mayer Jibani.md", "chapter"),
    ("p2-4", 2, "2-02", "শ্রীশ্রীমায়ের কোষ্ঠী", "2-02 Sri Sri Mayer Koshthi.md", "chapter"),
    ("p2-5", 2, "2-03", "১। স্বামী অরূপানন্দ", "2-03 Swami Arupananda.md", "chapter"),
    ("p2-6", 2, "2-04", "২। স্বামী ঈশানানন্দ", "2-04 Swami Ishanananda.md", "chapter"),
    ("anyanya", 2, "2-05", "অন্যান্য কথকগণ", "2-05 Anyanya Kathakgan.md", "chapter"),
]

SPEC_BY_ID = {s[0]: s for s in CHAPTER_SPECS}
ANCHOR_SET = {s[0] for s in CHAPTER_SPECS if s[0] != "anyanya"}

KNOWN_TEXTUAL_ISSUES = {
    "1-00-2": ["MISSING SOURCE PAGE: 'পরিচয়' starts abruptly on page (২) ('দাম্পত্যপ্রেম...'); page (১) is absent in RKMVU HTML."],
    "1-00-3": ["Page (৬)/(৭) transition carries '২' footer marker; page (৮) footnote contains duplicate fragment 'হয়াছে মাত্র।'."],
    "1-01": ["AI-OCR typos observed in source headings/dates (e.g. 'রথযাত্রা, ৩২ আষাঢ়, ১৩১৯', 'আক্ষীয়াটি', header '১৪' on p.94)."],
    "1-07": ["Source header/footer on p. 97/100/108 carries stray OCR artifacts; sloka footer on c[119] carries trailing '৯'."],
    "1-11": ["Header page-number mis-OCR on c[152] ('১৩১' for p.132)."],
    "2-03": ["Page 189 (c[209]) body/footnote collision: body ends '...যার যেমনটি এই' while footnote repeats 'কালে আসছে, যাচ্ছে।'; c[244] contained OCR placeholder 'There is no text in this image.' (skipped); c[223] header '২০৫' for p.203."],
    "2-04": ["Page 277 (c[297]) body/footnote collision: body ends '...নিজের পরে ঐ' while footnote repeats 'আশ্রমের খরচের জন্য দিয়ে এলুম।*'."],
    "2-05": ["Includes narrators (৩)–(২৫) ending with '—শ্রীমতী ক্ষীরোদবালা রায়, সিলেট' (p.369); c[317] inline duplicated header 'প্রামায়ের কথা ২৯৭'; c[365] header '৩৪৩' for p.345; occasional AI-OCR typos (e.g. 'অসমথ', 'বাঁয়া')."],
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
    if re.search(r"[।?!॥”’\)\]]\s*[০-৯0-9*]*$", t):
        return True
    return False


def table_to_md(table_div: Tag) -> str:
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
        return clean_ws(table_div.get_text(" | ", strip=True))
    max_cols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]
    lines = ["| " + " | ".join(c.replace("|", "\\|") for c in norm_rows[0]) + " |"]
    lines.append("| " + " | ".join("---" for _ in range(max_cols)) + " |")
    for r in norm_rows[1:]:
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
    return "\n".join(lines)


def main() -> None:
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    for old in STAGE_DIR.glob("*.md"):
        old.unlink()

    html_bytes = SOURCE_HTML.read_bytes()
    source_sha256 = hashlib.sha256(html_bytes).hexdigest()
    soup = BeautifulSoup(html_bytes.decode("utf-8"), "html.parser")
    pages = soup.select(".page-body-container")

    units_blocks = {s[0]: [] for s in CHAPTER_SPECS}
    units_pages = {s[0]: [] for s in CHAPTER_SPECS}
    current_id: Optional[str] = None
    page_join_count = 0

    for pg_idx, pg in enumerate(pages):
        # Skip Disclaimer/cover (0), interactive TOC (2), printed TOC (3), Part-2 cover plate (165)
        if pg_idx in (0, 2, 3, 165):
            continue
        printed_page_label = None
        if pg_idx >= 21:
            printed_page_label = pg_idx - 20  # p. 1..369
        first_para_on_page = True

        for child in pg.children:
            if not isinstance(child, Tag):
                continue
            cls = set(child.get("class", []))

            # Detect anchor inside child (e.g. span.sec-anchor#sec-1, #p2-6, etc.)
            anchor_id = None
            if child.get("id") in ANCHOR_SET:
                anchor_id = child.get("id")
            else:
                sp = child.find("span", class_="sec-anchor", id=True)
                if sp and sp["id"] in ANCHOR_SET:
                    anchor_id = sp["id"]

            if anchor_id:
                current_id = anchor_id
                first_para_on_page = False
                if printed_page_label and printed_page_label not in units_pages[current_id]:
                    units_pages[current_id].append(printed_page_label)
                # If the anchor element is just the bare heading / section number / page marker, don't emit duplicate
                raw_txt = clean_ws(child.get_text(" ", strip=True))
                if child.name == "p" and "page-number" in cls:
                    continue
                if child.name in ("h2", "h3") and raw_txt in {
                    "প্রকাশকের নিবেদন", "সারদামণি দেবী", "শ্রীশ্রীমায়ের কথা",
                    "চতুর্থ সংস্করণের নিবেদন", "শ্রীশ্রীমায়ের জীবনী",
                    "(২)", "(৩)", "(৫)", "(৬)", "(১০)",
                }:
                    continue
                # For sec-1 (if heading is h2 'শ্রীশ্রীমায়ের কথা'), handled above;
                # for p#sec-4 / p#sec-7 / p#sec-9 / p#sec-11 / p#sec-12 / p#p2-6 / h2#sec-8 / h2#sec-13 / h2#p2-4 / h2#p2-5: fall through to emit content!

            if current_id is None:
                continue

            if printed_page_label and printed_page_label not in units_pages[current_id]:
                units_pages[current_id].append(printed_page_label)

            # Skip navigation, page numbers, images, sidebars
            if "page-number" in cls or "sidebar" in cls or child.name in ("figure", "figcaption", "details"):
                continue

            if "centered-block" in cls:
                ftr = child.select_one(".footer")
                if ftr:
                    ftxt = clean_ws(ftr.get_text(" ", strip=True))
                    if not ftxt or ftxt == "There is no text in this image.":
                        continue
                    if pg_idx == 166 and "গুরু-পূর্ণিমা" in ftxt:
                        units_blocks[current_id].append(("para", f"**{ftxt}**"))
                    elif pg_idx == 119:
                        # Sanskrit verse + signature + trailing page number '৯'
                        units_blocks[current_id].append(("para", re.sub(r"\s+৯$", "", ftxt)))
                    elif pg_idx == 128:
                        units_blocks[current_id].append(("footnote", ftxt))
                    else:
                        units_blocks[current_id].append(("footnote", ftxt))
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
                # Some multi-column-rows contain child <p class="paragraph"> or plain columns
                inner_ps = child.find_all("p", class_="paragraph")
                if inner_ps and pg_idx == 304:
                    for ip in inner_ps:
                        pt = clean_ws(ip.get_text(" ", strip=True))
                        if pt:
                            units_blocks[current_id].append(("para", pt))
                    first_para_on_page = False
                    continue
                cols = [clean_ws(c.get_text(" ", strip=True)) for c in child.find_all(recursive=False) if clean_ws(c.get_text(" ", strip=True))]
                row_txt = clean_ws(child.get_text(" ", strip=True))
                if not row_txt or row_txt == "১৬৮":
                    continue
                if len(cols) >= 3 and current_id == "p2-4":
                    units_blocks[current_id].append(("block", "| " + " | ".join(c.replace("|", "\\|") for c in cols) + " |"))
                elif len(cols) == 2:
                    units_blocks[current_id].append(("para", f"{cols[0]} — {cols[1]}"))
                else:
                    units_blocks[current_id].append(("para", row_txt))
                first_para_on_page = False
                continue

            if child.name in ("h2", "h3", "h4"):
                htxt = clean_ws(child.get_text(" ", strip=True))
                if not htxt or htxt in {"Disclaimer", "শ্রীশ্রীমায়ের কথা", "—(অখণ্ড)—", "প্রথম ভাগ", "দ্বিতীয় ভাগ প্রথম সংস্করণের"}:
                    continue
                if current_id == "p2-4" and htxt.startswith("শ্রীশ্রীমায়ের কোষ্ঠী"):
                    # Keep the author/shaka line without duplicating H1
                    rest = htxt.replace("শ্রীশ্রীমায়ের কোষ্ঠী", "", 1).strip()
                    if rest:
                        units_blocks[current_id].append(("para", rest))
                    first_para_on_page = False
                    continue
                units_blocks[current_id].append(("heading", htxt))
                first_para_on_page = False
                continue

            if child.name == "p" and "paragraph" in cls:
                ptxt = clean_ws(child.get_text(" ", strip=True))
                if not ptxt:
                    continue
                # Detect exact transition from 2। স্বামী ঈশানানন্দ (p2-6) to অন্যান্য কথকগণ (anyanya) on pg 310
                if current_id == "p2-6" and ptxt.startswith("(৩)") and pg_idx == 310:
                    current_id = "anyanya"
                    if printed_page_label and printed_page_label not in units_pages[current_id]:
                        units_pages[current_id].append(printed_page_label)
                    first_para_on_page = False

                # Promote numbered narrator openings (৩)..(২৫) inside অন্যান্য কথকগণ to H2 if cleanly marked, or keep prose intact
                if current_id == "anyanya":
                    m_nar = re.match(r"^(\([৩-৯১-২][০-৯]?\))\s*(.*)$", ptxt)
                    if m_nar and m_nar.group(2):
                        units_blocks[current_id].append(("heading", m_nar.group(1)))
                        ptxt = m_nar.group(2)
                    elif re.fullmatch(r"\([০-৯]+\)", ptxt):
                        units_blocks[current_id].append(("heading", ptxt))
                        first_para_on_page = False
                        continue

                # Reconstruct paragraphs interrupted across page boundaries
                if first_para_on_page and units_blocks[current_id] and not anchor_id:
                    last_kind, last_val = units_blocks[current_id][-1]
                    if last_kind == "para" and not ends_sentence(last_val) and not ptxt.startswith(("—", "(", "১", "২", "৩", "৪", "৫", "৬", "৭", "৮", "৯")):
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

    for uid, part, ch_num, bn_title, filename, kind in CHAPTER_SPECS:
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
        status = "provisional_partial_missing_p1" if ch_num == "1-00-2" else ("provisional_with_source_defects" if issues else "provisional_clean_rkmvu")

        manifest_entries.append({
            "part": part,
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
        "book": "Ma Sarada Mayer Katha",
        "original_title": "শ্রীশ্রীমায়ের কথা (অখণ্ড)",
        "author": "A Compilation (Swami Arupananda et al.)",
        "publisher": "Udbodhan Karyalaya",
        "source_url": SOURCE_URL,
        "source_html_sha256": source_sha256,
        "source_edition": SOURCE_EDITION,
        "filename_convention": "P-NN Romanized Bengali Chapter Title.md (Part 1: 1-00-1..1-00-3, 1-01..1-13; Part 2: 2-00-1..2-00-2, 2-01..2-05)",
        "total_files": len(manifest_entries),
        "total_words": total_words,
        "total_chars": total_chars,
        "total_footnotes": total_footnotes,
        "cross_page_paragraph_joins": page_join_count,
        "provisional_authorization_note": "Authorized provisional acquisition from RKMVU AI-assisted HTML; missing frontmatter page (1) of Parichay and source defects recorded without silent reconstruction.",
        "chapters": manifest_entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Ma Sarada Mayer Katha: {len(manifest_entries)} files, {total_words} words, {total_footnotes} footnotes, {page_join_count} page joins.")


if __name__ == "__main__":
    main()
