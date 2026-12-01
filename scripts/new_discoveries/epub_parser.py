"""Deterministic EPUB parser producing styled Blocks in OPF spine order."""

from __future__ import annotations

import re
import warnings
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

from .pagination_repair import Block, normalize_unicode
from .rtf_parser import _Run, _coalesce_and_render_runs

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


def _collect_inline_runs(
    node: Tag | NavigableString,
    italic: bool = False,
    bold: bool = False,
    super_script: bool = False,
) -> list[_Run]:
    """Recursively flatten inline HTML elements into styled ``_Run`` objects."""
    if isinstance(node, NavigableString):
        txt = str(node)
        return [_Run(txt, italic, bold, super_script)] if txt else []

    if not isinstance(node, Tag):
        return []

    name = node.name.lower()
    if name == "br":
        return [_Run("\n", False, False, False)]
    if name in ("i", "em"):
        italic = True
    elif name in ("b", "strong"):
        bold = True
    elif name == "sup":
        super_script = True

    runs: list[_Run] = []
    for child in node.children:
        runs.extend(_collect_inline_runs(child, italic=italic, bold=bold, super_script=super_script))
    return runs


def _classify_css_blocks(zf: zipfile.ZipFile) -> tuple[set[str], set[str], set[str]]:
    """Inspect EPUB CSS files to identify quote, center, and italic block classes."""
    quote_classes: set[str] = set()
    center_classes: set[str] = set()
    italic_classes: set[str] = set()
    for nm in zf.namelist():
        if not nm.endswith(".css"):
            continue
        css = zf.read(nm).decode("utf-8", errors="replace")
        for m in re.finditer(r"\.(block_\w+|calibre\w*)\s*\{([^}]*)\}", css):
            cls_name, body = m.group(1), m.group(2).lower()
            if "text-align: center" in body:
                center_classes.add(cls_name)
            elif (
                "font-size: 0.8" in body
                or "margin-left" in body
                or "text-indent: 36pt" in body
                or bool(re.search(r"margin:\s*0\s+0\s+0\s+(?:1[4-9]|[2-9]\d|\d{3})(?:\.\d+)?pt", body))
            ):
                quote_classes.add(cls_name)
            if "font-style: italic" in body and "heading" not in body:
                italic_classes.add(cls_name)
    return quote_classes, center_classes, italic_classes


def parse_epub_blocks(path: Path) -> list[Block]:
    """Parse an EPUB archive into reading-order ``Block`` objects."""
    blocks: list[Block] = []
    block_idx = 0

    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        cxml = ET.fromstring(zf.read("META-INF/container.xml"))
        rootfile = cxml.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
        opf_path = rootfile.attrib["full-path"] if rootfile is not None else ""
        opf_dir = str(Path(opf_path).parent).replace("\\", "/")
        if opf_dir == ".":
            opf_dir = ""
        opf = ET.fromstring(zf.read(opf_path))
        opf_ns = "{http://www.idpf.org/2007/opf}"
        manifest = {it.attrib["id"]: it.attrib for it in opf.findall(f".//{opf_ns}manifest/{opf_ns}item")}

        quote_cls, center_cls, italic_cls = _classify_css_blocks(zf)

        for ir in opf.findall(f".//{opf_ns}spine/{opf_ns}itemref"):
            idref = ir.attrib.get("idref", "")
            if idref not in manifest:
                continue
            href_rel = manifest[idref]["href"]
            href = f"{opf_dir}/{href_rel}".lstrip("/") if opf_dir else href_rel
            if href not in names or "titlepage" in href.lower():
                continue

            soup = BeautifulSoup(zf.read(href), "lxml")
            body = soup.body or soup
            for el in body.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote"]):
                # Skip nested <p> inside <li> or <blockquote> to avoid double-emitting
                if el.name == "p" and el.find_parent(["li", "blockquote"]) is not None:
                    continue
                cls_set = set(el.get("class", []))
                is_italic_block = bool(cls_set & italic_cls)
                is_heading_tag = el.name in ("h1", "h2", "h3", "h4")
                runs = _collect_inline_runs(el, italic=is_italic_block and not is_heading_tag)
                rendered = _coalesce_and_render_runs(runs, is_heading=is_heading_tag)
                plain = normalize_unicode(el.get_text(" ", strip=True))
                if not plain:
                    continue
                if plain == "#":
                    blocks.append(Block(kind="page_break", text="#", raw_index=block_idx))
                elif re.fullmatch(r"[-—–_* ]{3,}", plain):
                    blocks.append(Block(kind="hr", text="---", raw_index=block_idx))
                elif is_heading_tag:
                    lvl = int(el.name[1])
                    blocks.append(Block(kind="heading", text=rendered, level=lvl, raw_index=block_idx))
                elif cls_set & center_cls:
                    blocks.append(Block(kind="center", text=rendered, raw_index=block_idx))
                elif el.name == "blockquote" or (cls_set & quote_cls):
                    blocks.append(Block(kind="quote", text=rendered, raw_index=block_idx))
                else:
                    blocks.append(Block(kind="paragraph", text=rendered, raw_index=block_idx))
                block_idx += 1

    return blocks
