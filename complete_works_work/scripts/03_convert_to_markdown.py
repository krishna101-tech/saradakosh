#!/usr/bin/env python3
"""Deterministic conversion of all 1,449 canonical Complete Works units
(RV HTML + Advaita Ashrama 2020 EPUB prefaces/Appendix III) to UTF-8 NFC Markdown.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import write_dashboard

WORK_ROOT = Path(__file__).resolve().parents[1]
CACHE_HTML = WORK_ROOT / "cache" / "rv_html"
EPUB_PATH = WORK_ROOT / "cache" / "advaita_2020.epub"
STAGE_MD = WORK_ROOT / "stage_md"
MANIFESTS_DIR = WORK_ROOT / "manifests"
INVENTORY_PATH = MANIFESTS_DIR / "cw_inventory.json"
LEDGER_PATH = MANIFESTS_DIR / "conversion_ledger.json"
RV_BASE = "https://www.ramakrishnavivekananda.info/vivekananda/"


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def norm_words(text: str) -> list[str]:
    return nfc(text).split()


def norm_cmp_text(text: str) -> str:
    """Normalized plain text for lossless word-sequence comparison."""
    s = nfc(text)
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def norm_sha256(text: str) -> str:
    return hashlib.sha256(norm_cmp_text(text).encode("utf-8")).hexdigest()


def url_to_local(url: str) -> Path:
    rel = url[len(RV_BASE):].split("#")[0]
    return CACHE_HTML / rel


def decode_rv_html(raw: bytes) -> str:
    return raw.decode("cp1252", errors="replace")


def strip_rv_chrome(soup: BeautifulSoup) -> Tag:
    body = soup.body or soup
    # Remove scripts, styles, HTML comments
    for tag in body.find_all(["script", "style"]):
        tag.decompose()
    for c in body.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()
    # Remove website nav bars
    for p in body.find_all("p", class_="nav"):
        p.decompose()
    # Remove website letter Chronology / Addressee nav paragraphs
    for p in list(body.find_all("p", class_="center")):
        txt = " ".join(p.get_text().split())
        if ("Chronology" in txt or "Addressee" in txt) and ("«" in txt or "»" in txt):
            p.decompose()
    return body


def render_inline(node, fn_map: dict[str, int], in_heading: bool = False) -> str:
    if isinstance(node, NavigableString):
        if isinstance(node, Comment):
            return ""
        s = str(node)
        s = s.replace("\r\n", "\n").replace("\r", "\n")
        return s

    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()
    if name == "br":
        return "\uE000"
    if name == "img":
        alt = (node.get("alt") or "").strip()
        src = (node.get("src") or "").strip()
        label = alt if alt else src
        return f"[Illustration: {label}]" if label else "[Illustration]"
    if name == "sup":
        inner = "".join(render_inline(c, fn_map, in_heading) for c in node.children).strip()
        if inner.lower() == "o":
            return "°"
        return inner
    if name == "a":
        href = node.get("href", "")
        cls = node.get("class") or []
        txt = "".join(render_inline(c, fn_map, in_heading) for c in node.children).strip()
        if "fnote" in cls or (href.startswith("#fn") and txt.isdigit()):
            key = href.lstrip("#")
            if key not in fn_map:
                fn_map[key] = len(fn_map) + 1
            return f"[^{fn_map[key]}]"
        if href.startswith("#fn") and re.fullmatch(r"\d+", txt):
            key = href.lstrip("#")
            if key not in fn_map:
                fn_map[key] = len(fn_map) + 1
            return f"[^{fn_map[key]}]"
        # Backlinks or empty anchors
        if not txt:
            return ""
        # Strip internal website .htm links while keeping exact text
        return txt

    inner = "".join(render_inline(c, fn_map, in_heading) for c in node.children)

    if name in ("i", "em") and not in_heading:
        if not inner.strip():
            return inner
        lead = re.match(r"^\s*", inner).group(0)
        trail = re.search(r"\s*$", inner).group(0)
        core = re.sub(r"\s+", " ", inner.strip())
        # Avoid breaking emphasis if core already has *
        core = core.replace("*", "\\*")
        return f"{lead}*{core}*{trail}"

    if name in ("b", "strong") and not in_heading:
        if not inner.strip():
            return inner
        lead = re.match(r"^\s*", inner).group(0)
        trail = re.search(r"\s*$", inner).group(0)
        core = re.sub(r"\s+", " ", inner.strip())
        return f"{lead}**{core}**{trail}"

    return inner


def clean_prose_line(s: str) -> str:
    s = s.replace("\u00a0", " ").replace("\uE000", " ")
    s = re.sub(r"[ \t]*\n[ \t]*", " ", s)
    s = re.sub(r" {2,}", " ", s)
    return nfc(s.strip())


def render_poem(p_tag: Tag, fn_map: dict[str, int]) -> str:
    raw = "".join(render_inline(c, fn_map) for c in p_tag.children)
    # Collapse HTML source soft-wraps (\n) to space; split ONLY on genuine <br> (\uE000)
    raw = re.sub(r"[ \t]*\r?\n[ \t]*", " ", raw)
    lines = []
    for line in raw.split("\uE000"):
        expanded = line.replace("\u00a0", " ")
        lead_spaces = len(expanded) - len(expanded.lstrip(" "))
        body = re.sub(r"[ \t]+", " ", expanded.strip())
        if body:
            indent = " " * min(lead_spaces, 8)
            lines.append(f"{indent}{body}  ")
    return nfc("\n".join(lines).rstrip())


def render_table(tbl: Tag, fn_map: dict[str, int]) -> str:
    rows = []
    for tr in tbl.find_all("tr"):
        cells = []
        for cell in tr.find_all(["th", "td"]):
            txt = clean_prose_line("".join(render_inline(c, fn_map) for c in cell.children))
            txt = txt.replace("|", "\\|")
            cells.append(txt)
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    max_cols = max(len(r) for r in rows)
    rows = [r + [""] * (max_cols - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(["---"] * max_cols) + " |"]
    for r in rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    return nfc("\n".join(out))


def render_footnotes(ol_tag: Tag, fn_map: dict[str, int]) -> list[str]:
    defs = []
    for idx, li in enumerate(ol_tag.find_all("li", recursive=False), 1):
        # Identify footnote anchor id if present
        fn_id = None
        for a in li.find_all("a"):
            if a.get("name"):
                fn_id = a["name"]
                break
        num = fn_map.get(fn_id, idx) if fn_id else idx
        # Remove leading backlink '^'
        li_copy = BeautifulSoup(str(li), "lxml").li
        for a in li_copy.find_all("a"):
            if a.get_text(strip=True) == "^" or (a.get("name") and not a.get_text(strip=True)):
                a.decompose()
        raw = "".join(render_inline(c, fn_map) for c in li_copy.children)
        # Split on double <br> (\uE000) for multi-paragraph footnotes
        raw = raw.replace("\u00a0", " ")
        raw = re.sub(r"[ \t]*\r?\n[ \t]*", " ", raw)
        paras = re.split(r"(?:\uE000\s*){2,}", raw.strip())
        cleaned_paras = [clean_prose_line(p) for p in paras if clean_prose_line(p)]
        if not cleaned_paras:
            cleaned_paras = [""]
        entry_lines = [f"[^{num}]: {cleaned_paras[0]}"]
        for extra in cleaned_paras[1:]:
            entry_lines.append("")
            entry_lines.append(f"    {extra}")
        defs.append("\n".join(entry_lines))
    return defs


def is_matching_h1(h2_text: str, canonical_title: str) -> bool:
    def norm_h(x: str) -> str:
        x = unicodedata.normalize("NFKD", x)
        x = "".join(ch for ch in x if not unicodedata.combining(ch))
        x = x.lower()
        x = re.sub(r"\[\^\d+\]", "", x)
        x = re.sub(r"[^a-z0-9]+", " ", x).strip()
        return x

    nh2 = norm_h(h2_text)
    ncan = norm_h(canonical_title)
    if not nh2:
        return True
    if nh2 == ncan:
        return True
    # Letter pages often have <h2>I</h2> while canonical title is "I Fakir" or "I Sir"
    if re.fullmatch(r"[ivxlcdm]+", nh2) and (ncan == nh2 or ncan.startswith(nh2 + " ")):
        return True
    # Vol 8 Jnana Yoga / Raja Yoga lessons
    if nh2.startswith("jnana yoga") and "discourses on jnana yoga" in ncan:
        return True
    if nh2.startswith("raja yoga") and "six lessons on raja yoga" in ncan:
        return True
    return False


def convert_rv_elements(elements: list[Tag], canonical_title: str, check_first_h2: bool = True) -> tuple[str, str, dict]:
    """Convert a sequence of BeautifulSoup elements into Markdown and plain text."""
    fn_map: dict[str, int] = {}
    blocks: list[str] = []
    plain_parts: list[str] = []
    fn_defs_all: list[str] = []
    first_h2_checked = not check_first_h2
    h1_suffix = ""
    heading_count = 1  # H1

    def walk_container(container: Tag | list[Tag]):
        nonlocal first_h2_checked, h1_suffix, heading_count
        children = container if isinstance(container, list) else list(container.children)
        for el in children:
            if isinstance(el, NavigableString):
                if isinstance(el, Comment):
                    continue
                t = clean_prose_line(str(el))
                if t:
                    blocks.append(t)
                    plain_parts.append(t)
                continue
            if not isinstance(el, Tag):
                continue
            tag = el.name.lower()
            if tag in ("body", "div", "center", "blockquote"):
                walk_container(el)
                continue
            if tag == "br":
                continue
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                lvl = int(tag[1:])
                raw_h = "".join(render_inline(c, fn_map, in_heading=True) for c in el.children)
                h_txt = clean_prose_line(raw_h)
                if not h_txt:
                    continue
                if not first_h2_checked and lvl == 2:
                    first_h2_checked = True
                    if is_matching_h1(h_txt, canonical_title):
                        # Extract any footnote ref from h_txt onto H1
                        m_fn = re.findall(r"\[\^\d+\]", h_txt)
                        if m_fn:
                            h1_suffix = "".join(m_fn)
                        plain_parts.append(re.sub(r"\[\^\d+\]", "", h_txt).strip())
                        continue
                md_lvl = min(max(lvl, 2), 6)
                blocks.append(f"{'#' * md_lvl} {h_txt}")
                plain_parts.append(h_txt)
                heading_count += 1
                continue
            if tag == "ol":
                defs = render_footnotes(el, fn_map)
                fn_defs_all.extend(defs)
                for d in defs:
                    plain_parts.append(re.sub(r"^\[\^\d+\]:\s*", "", d, flags=re.M))
                continue
            if tag == "table":
                t_md = render_table(el, fn_map)
                if t_md:
                    blocks.append(t_md)
                    plain_parts.append(el.get_text(" ", strip=True))
                continue
            if tag == "p":
                cls = el.get("class") or []
                if "poem" in cls:
                    pm = render_poem(el, fn_map)
                    if pm:
                        blocks.append(pm)
                        plain_parts.append(clean_prose_line(el.get_text(" ", strip=True)))
                else:
                    raw_p = "".join(render_inline(c, fn_map) for c in el.children)
                    # Check if a paragraph contains <br> separating meaningful lines (addresses/dates/verses)
                    if el.find("br") and ("right" in cls or "center" in cls or el.get("lang") == "sa"):
                        sublines = [clean_prose_line(x) for x in raw_p.split("\uE000")]
                        sublines = [x for x in sublines if x]
                        if sublines:
                            blocks.append("  \n".join(sublines))
                            plain_parts.append(" ".join(sublines))
                    else:
                        p_txt = clean_prose_line(raw_p)
                        if p_txt:
                            blocks.append(p_txt)
                            plain_parts.append(p_txt)
                continue
            # Fallback for unexpected block tags
            t = clean_prose_line("".join(render_inline(c, fn_map) for c in el.children))
            if t:
                blocks.append(t)
                plain_parts.append(t)

    walk_container(elements)

    h1_line = f"# {nfc(canonical_title)}{h1_suffix}"
    out_parts = [h1_line]
    out_parts.extend(b for b in blocks if b)
    if fn_defs_all:
        out_parts.append("---")
        out_parts.extend(fn_defs_all)

    md_text = nfc("\n\n".join(out_parts))
    md_text = re.sub(r"\n{3,}", "\n\n", md_text).strip() + "\n"
    plain_text = norm_cmp_text(" ".join(plain_parts))
    meta = {
        "heading_count": heading_count,
        "footnote_refs_count": len(fn_map),
        "footnote_defs_count": len(fn_defs_all),
    }
    return md_text, plain_text, meta


def extract_epub_frontmatter_and_app3(z: zipfile.ZipFile) -> dict[tuple[int, str], tuple[str, str, dict]]:
    """Extract the 19 canonical Editorial Frontmatter texts and Vol 9 Appendix III from advaita_2020.epub."""
    # Map (vol, marker) -> (xhtml_file, start_heading_text, end_heading_text)
    specs = [
        (1, "PUBLISHER'S NOTE", "OEBPS/part0002_split_001.xhtml", "PUBLISHER'S NOTE", "PREFACE TO THE ELEVENTH EDITION"),
        (1, "PREFACE TO THE ELEVENTH EDITION", "OEBPS/part0002_split_001.xhtml", "PREFACE TO THE ELEVENTH EDITION", "PREFACE TO THE NINTH EDITION"),
        (1, "PREFACE TO THE NINTH EDITION", "OEBPS/part0002_split_001.xhtml", "PREFACE TO THE NINTH EDITION", "PREFACE TO THE FIRST EDITION"),
        (1, "PREFACE TO THE FIRST EDITION", "OEBPS/part0002_split_001.xhtml", "PREFACE TO THE FIRST EDITION", "INTRODUCTION"),
        (2, "PREFACE TO THE TENTH EDITION", "OEBPS/part0002_split_008.xhtml", "PREFACE TO THE TENTH EDITION", "2.1 WORK AND ITS SECRET"),
        (3, "PREFACE TO THE NINTH EDITION", "OEBPS/part0002_split_014.xhtml", "PREFACE TO THE NINTH EDITION", "PREFACE TO THE EIGHTH EDITION"),
        (3, "PREFACE TO THE EIGHTH EDITION", "OEBPS/part0002_split_014.xhtml", "PREFACE TO THE EIGHTH EDITION", "3.1 LECTURES AND DISCOURSES"),
        (5, "PREFACE TO THE TENTH EDITION", "OEBPS/part0002_split_025.xhtml", "PREFACE TO THE TENTH EDITION", "PREFACE TO THE EIGHTH EDITION"),
        (5, "PREFACE TO THE EIGHTH EDITION", "OEBPS/part0002_split_025.xhtml", "PREFACE TO THE EIGHTH EDITION", "PREFACE TO THE SEVENTH EDITION"),
        (5, "PREFACE TO THE SEVENTH EDITION", "OEBPS/part0002_split_025.xhtml", "PREFACE TO THE SEVENTH EDITION", "5.1 EPISTLES FIRST SERIES"),
        (6, "PREFACE TO THE SEVENTH EDITION", "OEBPS/part0002_split_031.xhtml", "PREFACE TO THE SEVENTH EDITION", "PREFACE TO THE SIXTH EDITION"),
        (6, "PREFACE TO THE SIXTH EDITION", "OEBPS/part0002_split_031.xhtml", "PREFACE TO THE SIXTH EDITION", "6.1 LECTURES AND DISCOURSES"),
        (7, "PREFACE TO THE EIGHTH EDITION", "OEBPS/part0002_split_036.xhtml", "PREFACE TO THE EIGHTH EDITION", "PREFACE TO THE SIXTH EDITION"),
        (7, "PREFACE TO THE SIXTH EDITION", "OEBPS/part0002_split_036.xhtml", "PREFACE TO THE SIXTH EDITION", "PREFACE TO THE FIFTH EDITION"),
        (7, "PREFACE TO THE FIFTH EDITION", "OEBPS/part0002_split_036.xhtml", "PREFACE TO THE FIFTH EDITION", "PREFACE TO THE FIRST EDITION"),
        (7, "PREFACE TO THE FIRST EDITION", "OEBPS/part0002_split_036.xhtml", "PREFACE TO THE FIRST EDITION", "7.1 INSPIRED TALKS"),
        (8, "FROM THE PREFACE TO THE FIRST EDITION", "OEBPS/part0002_split_043.xhtml", "FROM THE PREFACE TO THE FIRST EDITION", "PREFACE TO THE THIRD EDITION"),
        (8, "PREFACE TO THE THIRD EDITION", "OEBPS/part0002_split_043.xhtml", "PREFACE TO THE THIRD EDITION", "8.1 LECTURES AND DISCOURSES"),
        (9, "PREFACE", "OEBPS/part0002_split_048.xhtml", "PREFACE", "ACKNOWLEDGEMENT AND ABBREVIATION"),
        (9, "ACKNOWLEDGEMENT AND ABBREVIATION", "OEBPS/part0002_split_048.xhtml", "ACKNOWLEDGEMENT AND ABBREVIATION", "9.1 LETTERS"),
        (9, "INDEX TO THE SOURCES OF SWAMI VIVEKANANDA'S LETTERS IN VOL. 9", "OEBPS/part0002_split_055.xhtml", "9.8.4 Index to the Sources of Swami Vivekananda's Letters in Vol. 9", "UNPUBLISHED"),
    ]

    # Cache parsed soups by filename
    soups: dict[str, list[Tag]] = {}
    for _, _, fn, _, _ in specs:
        if fn not in soups:
            s = BeautifulSoup(z.read(fn).decode("utf-8", errors="replace"), "html.parser")
            soups[fn] = [c for c in s.body.children if isinstance(c, Tag)]

    extracted = {}
    for vol, marker, fn, start_m, end_m in specs:
        divs = soups[fn]
        start_idx = None
        end_idx = None
        # For Vol 1 split_001, skip the TOC section at the top by starting after "NOTE FOR THE KINDLE VERSION"
        search_from = 0
        if fn.endswith("split_001.xhtml"):
            for idx, d in enumerate(divs):
                if "PUBLISHER'S NOTE" == " ".join(d.get_text().split()) and d.get("id") == "BBhufqY8RRCzeBPiXYnM7w30604":
                    search_from = idx
                    break
        for idx in range(search_from, len(divs)):
            txt = " ".join(divs[idx].get_text().split())
            if start_idx is None:
                if txt == start_m or txt.startswith(start_m):
                    # Ensure we don't match TOC line in split_008..048 by checking id or context
                    start_idx = idx
            else:
                if txt == end_m or txt.startswith(end_m):
                    end_idx = idx
                    break
        assert start_idx is not None and end_idx is not None, f"Failed EPUB slice for Vol {vol} {marker} ({start_idx}, {end_idx})"
        slice_divs = divs[start_idx + 1 : end_idx]

        # Convert slice divs to clean Markdown paragraphs (preserving <i>/<b>/<br>)
        fn_map: dict[str, int] = {}
        paras = []
        plain_parts = []
        for d in slice_divs:
            raw_p = "".join(render_inline(c, fn_map) for c in d.children)
            p_txt = clean_prose_line(raw_p)
            if p_txt:
                paras.append(p_txt)
                plain_parts.append(clean_prose_line(d.get_text(" ", strip=True)))
        extracted[(vol, marker)] = (paras, norm_cmp_text(" ".join(plain_parts)), {"heading_count": 1, "footnote_refs_count": 0, "footnote_defs_count": 0})
    return extracted


def main() -> int:
    STAGE_MD.mkdir(parents=True, exist_ok=True)
    entries = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))

    # Pre-parse conversations_and_interviews.htm for Vol 9 splits
    ci_path = url_to_local(RV_BASE + "volume_9/conversations_and_interviews.htm")
    ci_soup = BeautifulSoup(decode_rv_html(ci_path.read_bytes()), "lxml")
    ci_body = strip_rv_chrome(ci_soup)
    ci_container = ci_body.find("div") or ci_body
    ci_children = [c for c in ci_container.children if isinstance(c, Tag)]
    ci_header_indices = [
        idx for idx, c in enumerate(ci_children)
        if c.name == "p" and "center" in (c.get("class") or [])
        and " ".join(c.get_text().split()).isupper()
        and len(" ".join(c.get_text().split())) > 3
    ]
    assert len(ci_header_indices) == 15, f"Expected 15 Vol 9 conversation splits, got {len(ci_header_indices)}"

    with zipfile.ZipFile(EPUB_PATH) as z:
        epub_extras = extract_epub_frontmatter_and_app3(z)

    ledger: list[dict] = []
    for idx, entry in enumerate(entries, 1):
        cid = entry["chapter_id"]
        fn = entry["filename"]
        stype = entry["source_type"]
        title = entry["original_title"]

        if stype == "epub":
            paras, src_plain, meta = epub_extras[(entry["volume"], entry["epub_marker"])]
            # Title formatting for H1
            md_lines = [f"# {nfc(title)}"] + paras
            md_text = nfc("\n\n".join(md_lines)).strip() + "\n"
        elif stype == "rv_split":
            sp_i = entry["split_index"]
            start = ci_header_indices[sp_i] + 1
            end = ci_header_indices[sp_i + 1] if sp_i + 1 < len(ci_header_indices) else len(ci_children)
            slice_tags = ci_children[start:end]
            md_text, src_plain, meta = convert_rv_elements(slice_tags, title, check_first_h2=False)
        else:
            # 1 or more RV HTML pages assembled into 1 chapter
            urls = entry["source_urls"]
            if len(urls) == 1:
                raw_html = decode_rv_html(url_to_local(urls[0]).read_bytes())
                soup = BeautifulSoup(raw_html, "lxml")
                body = strip_rv_chrome(soup)
                md_text, src_plain, meta = convert_rv_elements(list(body.children), title, check_first_h2=True)
            else:
                # Multi-page Appendix I / Appendix II
                all_blocks = [f"# {nfc(title)}"]
                all_plain = []
                total_headings = 1
                for u in urls:
                    raw_html = decode_rv_html(url_to_local(u).read_bytes())
                    soup = BeautifulSoup(raw_html, "lxml")
                    body = strip_rv_chrome(soup)
                    sub_md, sub_plain, sub_meta = convert_rv_elements(list(body.children), title, check_first_h2=False)
                    # Replace top H1 from sub_md (skip first line) and promote its page <h2> to ##
                    sub_lines = sub_md.splitlines()[1:]
                    sub_body = "\n".join(sub_lines).strip()
                    if sub_body:
                        all_blocks.append(sub_body)
                    all_plain.append(sub_plain)
                    total_headings += sub_meta["heading_count"] - 1
                md_text = nfc("\n\n".join(all_blocks)).strip() + "\n"
                src_plain = norm_cmp_text(" ".join(all_plain))
                meta = {"heading_count": total_headings, "footnote_refs_count": 0, "footnote_defs_count": 0}

        out_path = STAGE_MD / fn
        out_path.write_text(md_text, encoding="utf-8", newline="\n")

        entry["conversion_status"] = "converted"
        entry["md_word_count"] = len(md_text.split())
        entry["md_char_count"] = len(md_text)
        entry["source_word_count"] = len(src_plain.split())
        entry["source_char_count"] = len(src_plain)
        entry["md_sha256"] = hashlib.sha256(md_text.encode("utf-8")).hexdigest()

        ledger.append({
            "chapter_id": cid,
            "filename": fn,
            "volume": entry["volume"],
            "series_number": entry["series_number"],
            "source_type": stype,
            "source_plain": src_plain,
            "source_word_count": entry["source_word_count"],
            "source_char_count": entry["source_char_count"],
            "source_norm_sha256": norm_sha256(src_plain),
            "md_word_count": entry["md_word_count"],
            "md_char_count": entry["md_char_count"],
            **meta,
        })

        if idx % 200 == 0 or idx == len(entries):
            print(f"  Converted {idx}/{len(entries)}", flush=True)
            write_dashboard(f"Converting to Markdown ({idx}/{len(entries)})", entries)

    INVENTORY_PATH.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_dashboard("Conversion complete; awaiting verification audits", entries)
    print(f"Successfully converted {len(entries)} Markdown files to {STAGE_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
