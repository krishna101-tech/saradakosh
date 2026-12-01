"""Deterministic RTF parser producing styled Blocks for corpus conversion."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .pagination_repair import Block, normalize_unicode

RTF_TOKEN_RE = re.compile(
    r"([\{\}])"
    r"|\\([\\\{\}~_\-\r\n])"
    r"|\\'([0-9a-fA-F]{2})"
    r"|\\\*\\([a-zA-Z]+)(?:-?\d+)?[ ]?"
    r"|\\([a-zA-Z]+)(-?\d+)?[ ]?"
    r"|([\r\n]+)"
    r"|([^\\\{\}\r\n]+)"
)

SKIP_DESTINATIONS: frozenset[str] = frozenset({
    "fonttbl", "colortbl", "stylesheet", "info", "pict", "shppict", "object",
    "fldinst", "header", "footer", "headerl", "headerr", "headerf",
    "footerl", "footerr", "footerf", "listtable", "listoverridetable",
    "revtbl", "rsidtbl", "xmlnstbl", "datastore", "themedata",
    "colorschememapping", "latentstyles", "pnseclvl", "generator",
    "xe", "tc", "rxe", "bkmkstart", "bkmkend", "ftnsep", "ftnsepc",
    "aftnsep", "aftnsepc",
})


@dataclass
class _Run:
    text: str
    italic: bool = False
    bold: bool = False
    super_script: bool = False


def _coalesce_and_render_runs(runs: list[_Run], is_heading: bool = False) -> str:
    """Coalesce adjacent RTF runs with identical styles and emit clean Markdown."""
    if not runs:
        return ""
    merged: list[_Run] = []
    for r in runs:
        if not r.text:
            continue
        if merged and (
            merged[-1].italic == r.italic
            and merged[-1].bold == r.bold
            and merged[-1].super_script == r.super_script
        ):
            merged[-1].text += r.text
        else:
            merged.append(_Run(r.text, r.italic, r.bold, r.super_script))

    out: list[str] = []
    for r in merged:
        txt = r.text
        if not txt.strip():
            out.append(txt)
            continue
        lead_ws = txt[: len(txt) - len(txt.lstrip())]
        trail_ws = txt[len(txt.rstrip()) :]
        core = txt.strip()
        if r.super_script and not is_heading and re.fullmatch(r"[\d\*†‡]{1,4}", core):
            rendered = f"<sup>{core}</sup>"
        elif is_heading:
            rendered = core
        elif r.bold and r.italic:
            rendered = f"***{core}***"
        elif r.bold:
            rendered = f"**{core}**"
        elif r.italic:
            # Guard against lone punctuation/digits accidentally italicised in RTF
            if any(ch.isalpha() for ch in core):
                rendered = f"*{core}*"
            else:
                rendered = core
        else:
            rendered = core
        out.append(f"{lead_ws}{rendered}{trail_ws}")

    res = "".join(out)
    # Clean accidental "**foo****bar**" or "*foo**bar*" collisions at style boundaries
    res = re.sub(r"\*{2}(?=\*{2})", "", res)
    # Normalize multiple tabs/spaces inside running prose while keeping note tabs meaningful
    res = re.sub(r"[ \t\u00a0]+", " ", res)
    return normalize_unicode(res.strip())


def parse_rtf_blocks(source: Path | bytes) -> list[Block]:
    """Parse an RTF file or bytes payload into structural ``Block`` items."""
    raw = source.read_bytes() if isinstance(source, Path) else source
    head = raw[:2500].decode("latin-1", errors="ignore")
    m_cp = re.search(r"\\ansicpg(\d+)", head)
    encoding = f"cp{m_cp.group(1)}" if m_cp else "cp1252"
    try:
        src = raw.decode(encoding, errors="replace")
    except LookupError:
        src = raw.decode("cp1252", errors="replace")

    # Stack entry: (uc_skip, skip, italic, bold, super_script, plain_state)
    stack: list[tuple[int, bool, bool, bool, bool]] = []
    uc_skip = 1
    skip = False
    italic = False
    bold = False
    super_script = False
    skip_chars_pending = 0

    # Paragraph-level properties
    p_centered = False
    p_left_indent = 0
    p_first_indent = 0
    current_runs: list[_Run] = []
    blocks: list[Block] = []
    block_idx = 0

    def flush_paragraph() -> None:
        nonlocal block_idx, current_runs
        plain = "".join(r.text for r in current_runs).strip()
        if plain:
            # Classify block kind
            if plain == "#":
                blocks.append(Block(kind="page_break", text="#", raw_index=block_idx))
            elif re.fullmatch(r"[-—–_* ]{3,}", plain):
                blocks.append(Block(kind="hr", text="---", raw_index=block_idx))
            else:
                is_heading_candidate = bool(re.match(
                    r"^(?:VOLUME|PUBLISHER'S NOTE|AUTHOR'S NOTE.*|PROLOGUE|EPILOGUE|CH(?:APTER)?[\s_]+(?:ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE|THIRTEEN|FOURTEEN|FIFTEEN|SIXTEEN|\d+)|APPENDI(?:X|CES).*|NOTES?\s+FOR\s+.*|REQUIESCAT IN PACE|ABBREVIATIONS.*|BIBLIOGRAPHY|ENDNOTES|[1-9]|1[0-9]|I|II|III|IV|V)$",
                    plain.replace("#", "").strip(),
                    re.I,
                ))
                txt = _coalesce_and_render_runs(current_runs, is_heading=is_heading_candidate)
                if txt == "#":
                    blocks.append(Block(kind="page_break", text="#", raw_index=block_idx))
                elif re.fullmatch(r"[-—–_* ]{3,}", txt.replace("\\*", "*")):
                    blocks.append(Block(kind="hr", text="---", raw_index=block_idx))
                elif p_centered:
                    blocks.append(Block(kind="center", text=txt, raw_index=block_idx))
                elif p_left_indent >= 300 and p_first_indent >= -50:
                    # Indented block quote / verse (exclude negative hanging-indent note tables)
                    blocks.append(Block(kind="quote", text=txt, raw_index=block_idx))
                else:
                    blocks.append(Block(kind="paragraph", text=txt, raw_index=block_idx))
            block_idx += 1
        current_runs = []

    for m in RTF_TOKEN_RE.finditer(src):
        g_brace, g_esc, g_hex, g_star, g_word, g_param, g_nl, g_text = m.groups()
        if g_brace:
            skip_chars_pending = 0
            if g_brace == "{":
                stack.append((uc_skip, skip, italic, bold, super_script))
            elif stack:
                uc_skip, skip, italic, bold, super_script = stack.pop()
        elif g_esc:
            if skip_chars_pending > 0:
                skip_chars_pending -= 1
                continue
            if not skip:
                # '\-' in RTF is an optional discretionary hyphen (hidden unless wrapped); '\_' is a nonbreaking hyphen.
                ch_map = {"\\": "\\", "{": "{", "}": "}", "~": " ", "_": "-", "-": "", "\r": "\n", "\n": "\n"}
                val = ch_map.get(g_esc, g_esc)
                if val == "\n":
                    flush_paragraph()
                else:
                    current_runs.append(_Run(val, italic, bold, super_script))
        elif g_hex:
            if skip_chars_pending > 0:
                skip_chars_pending -= 1
                continue
            if not skip:
                ch = bytes.fromhex(g_hex).decode(encoding, errors="replace")
                current_runs.append(_Run(ch, italic, bold, super_script))
        elif g_star:
            skip_chars_pending = 0
            skip = True
        elif g_word:
            skip_chars_pending = 0
            if g_word in SKIP_DESTINATIONS:
                skip = True
            elif g_word == "uc" and g_param is not None:
                uc_skip = int(g_param)
            elif g_word == "u" and g_param is not None:
                code = int(g_param)
                if code < 0:
                    code += 65536
                if not skip:
                    current_runs.append(_Run(chr(code), italic, bold, super_script))
                skip_chars_pending = uc_skip
            elif not skip:
                if g_word == "pard":
                    p_centered = False
                    p_left_indent = 0
                    p_first_indent = 0
                elif g_word == "qc":
                    p_centered = True
                elif g_word in ("ql", "qj", "qr"):
                    p_centered = False
                elif g_word == "li" and g_param is not None:
                    p_left_indent = int(g_param)
                elif g_word == "fi" and g_param is not None:
                    p_first_indent = int(g_param)
                elif g_word == "plain":
                    italic = False
                    bold = False
                    super_script = False
                elif g_word == "i":
                    italic = g_param != "0"
                elif g_word == "b":
                    bold = g_param != "0"
                elif g_word == "super":
                    super_script = True
                elif g_word in ("nosupersub", "sub"):
                    super_script = False
                elif g_word in ("par", "line"):
                    flush_paragraph()
                elif g_word == "page":
                    flush_paragraph()
                    blocks.append(Block(kind="page_break", text="#", raw_index=block_idx))
                    block_idx += 1
                elif g_word == "tab":
                    current_runs.append(_Run(" ", False, False, False))
                elif g_word == "emdash":
                    current_runs.append(_Run("—", italic, bold, super_script))
                elif g_word == "endash":
                    current_runs.append(_Run("–", italic, bold, super_script))
                elif g_word == "lquote":
                    current_runs.append(_Run("‘", italic, bold, super_script))
                elif g_word == "rquote":
                    current_runs.append(_Run("’", italic, bold, super_script))
                elif g_word == "ldblquote":
                    current_runs.append(_Run("“", italic, bold, super_script))
                elif g_word == "rdblquote":
                    current_runs.append(_Run("”", italic, bold, super_script))
                elif g_word == "bullet":
                    current_runs.append(_Run("•", italic, bold, super_script))
        elif g_nl:
            continue
        elif g_text:
            if skip_chars_pending > 0:
                if len(g_text) <= skip_chars_pending:
                    skip_chars_pending -= len(g_text)
                    continue
                g_text = g_text[skip_chars_pending:]
                skip_chars_pending = 0
            if not skip:
                current_runs.append(_Run(g_text, italic, bold, super_script))

    flush_paragraph()
    return blocks
