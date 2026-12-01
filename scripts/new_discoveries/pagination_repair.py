"""Deterministic page-break classification and text reconstruction."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Literal

# Common standalone English words (never joined as unhyphenated prefix fragments)
COMMON_STANDALONE_WORDS: frozenset[str] = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "done", "for", "from", "god", "had",
    "has", "have", "he", "her", "here", "him", "his", "how", "i", "if", "in",
    "into", "is", "it", "its", "know", "let", "made", "make", "man", "many",
    "may", "me", "men", "might", "more", "most", "much", "must", "my", "near",
    "never", "new", "no", "nor", "not", "now", "of", "off", "old", "on", "one",
    "only", "or", "other", "our", "out", "over", "own", "part", "put", "quite",
    "said", "same", "saw", "say", "see", "set", "she", "should", "so", "some",
    "soon", "such", "than", "that", "the", "their", "them", "then", "there",
    "these", "they", "this", "those", "though", "through", "to", "told", "too",
    "two", "under", "up", "upon", "us", "use", "very", "was", "way", "we",
    "well", "went", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "within", "without", "would", "you", "your",
})

# Header lines repeated after pagination breaks inside endnotes / spines
REPEATED_HEADER_RE = re.compile(
    r"^(?:"
    r"Page\s+Symbol\s+Note"
    r"|Volume\s+\d+\s+.+\bpage\s+\d+"
    r")$",
    re.IGNORECASE,
)

# Inline page callouts injected at start of note continuations after a page break,
# e.g. "p.70 did not know", "p.88 (contd.)", "p. 32 7 (cont) faith...", "P· 75"
INLINE_NOTE_CONT_RE = re.compile(
    r"^(?P<prefix>(?:[Pp][·.]?\s*\d(?:[\doO ]{0,4}\d)?\s*(?:\(\s*contd?\.?\s*\)|contd?\.?)?|\(\s*contd?\.?\s*\)))(?=\s|$|[a-zA-Z“\"'(\[—–])"
)

# Standalone entire block that is only a note continuation header (e.g. "p.88 (contd.)" or "P· 75")
STANDALONE_HEADER_LINE_RE = re.compile(
    r"^(?:[Pp][·.]?\s*\d(?:[\doO ]{0,4}\d)?\s*(?:\(\s*contd?\.?\s*\)|contd?\.?)?|\(\s*contd?\.?\s*\))$",
    re.IGNORECASE,
)

# OCR/gutter split inside an EPUB/RTF Note paragraph where "(cont.)" was merged between words
INLINE_MID_CONT_RE = re.compile(
    r"^(?P<head_p>[Pp][·.]?\s*\d(?:[\doO ]{0,4}\d)?\s+)(?P<body>[^\*].*?)\s+\(\s*contd?\.?\s*\)\s*(?P<tail>.+)$"
)
# Word split by an inline note continuation tag: "Conp. 342 (cont) ferences"
MID_WORD_CONT_RE = re.compile(
    r"(?P<left>[A-Za-z]+)[Pp][·.]?\s*\d+\s*\(\s*contd?\.?\s*\)\s*(?P<right>[a-z]+)"
)
# Mid-sentence inline P· 75 or p. 36 (cont) gutter leak inside Notes: "go back P· 75 to West" / "not the p. 36 (cont) least"
GUTTER_PAGE_IN_NOTE_RE = re.compile(
    r"([a-z])\s+P[·.]\s*\d+\s+(?=[a-z])"
)
GUTTER_PAGE_CONT_IN_NOTE_RE = re.compile(
    r"(\S)\s+[Pp][·.]?\s*\d+\s*\(\s*contd?\.?\s*\)\s*(?=[a-z])"
)
GUTTER_CONTD_IN_NOTE_RE = re.compile(
    r"\s*\(\s*contd?\.?\s*\)\s*(?!:)"
)


def _clean_inline_note_leaks(text: str) -> str:
    """Strip two-column/gutter OCR artifacts inside Notes without disturbing editorial '(cont.):' labels."""
    if re.search(r"\(\s*contd?\.?\s*\)\s*:", text, re.I):
        return text
    out = MID_WORD_CONT_RE.sub(lambda m: m.group("left") + m.group("right"), text)
    out = GUTTER_PAGE_CONT_IN_NOTE_RE.sub(r"\1 ", out)
    out = GUTTER_PAGE_IN_NOTE_RE.sub(r"\1 ", out)
    if not STANDALONE_HEADER_LINE_RE.match(out.strip()):
        out = re.sub(
            r"(\S)\s*\(\s*contd?\.?\s*\)\s*([&\w])",
            lambda m: f"{m.group(1)} {m.group(2)}" if m.group(2) != "&" else f"{m.group(1)} & ",
            out,
        )
        out = GUTTER_CONTD_IN_NOTE_RE.sub(" ", out)
        out = re.sub(r" {2,}", " ", out).strip()
    return out

# Standalone note continuation header like "18 cont.\tThe chances are..." or "278 cont.\t..."
STANDALONE_NOTE_CONT_RE = re.compile(
    r"^(?P<prefix>(?:p\.?\s*)?\d+\s+cont\.?)\s+(?P<rest>.+)$",
    re.IGNORECASE,
)

# Genuine numbered/starred new note entry (do NOT merge into preceding note).
# Handles OCR 'I' for '1' inside page numbers like 'p. 52 I *' and middots like 'P· 54 *'.
NEW_NOTE_ENTRY_RE = re.compile(
    r"^(?:[Pp][·.]?\s*\d[\dIoO ]{0,6}\s*\*{1,3}|(?:p\.?\s*)?\d+\s+cont\.?\s*$|\*{1,3}\s+)",
    re.IGNORECASE,
)


@dataclass
class Block:
    """Logical structural block emitted by RTF/EPUB parsers before repair."""

    kind: Literal["paragraph", "heading", "quote", "center", "page_break", "hr"]
    text: str
    level: int = 0
    page_break: bool = False
    raw_index: int = -1


@dataclass
class BoundaryEvent:
    """Audit record for a single pagination boundary resolution."""

    volume: int
    chapter_id: str
    event_type: str
    decision: str
    left_excerpt: str
    right_excerpt: str
    repaired_excerpt: str


def normalize_unicode(text: str) -> str:
    """Apply NFC normalization and standardize line endings."""
    text = unicodedata.normalize("NFC", text)
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _extract_edge_tokens(left: str, right: str) -> tuple[str, str]:
    """Return trailing alpha token (without trailing hyphen) and leading alpha token."""
    m1 = re.search(r"([A-Za-z]+)-{0,2}$", left)
    m2 = re.match(r"^([A-Za-z]+)", right)
    return (m1.group(1) if m1 else ""), (m2.group(1) if m2 else "")


def resolve_split_join(
    left: str,
    right: str,
    known_vocab: set[str] | dict[str, int],
    in_notes: bool = False,
) -> tuple[str, str, str]:
    """
    Decide how to join ``left`` and ``right`` across a pagination boundary.

    Returns ``(joined_text, decision_code, stripped_header_if_any)``.
    """
    vocab_freq = (lambda w: known_vocab.get(w, 0)) if isinstance(known_vocab, dict) else (lambda w: 1 if w in known_vocab else 0)
    stripped = ""
    right_clean = right.lstrip()

    # Handle inline note continuation headers such as "p. 70   did not know" or "(cont.) transcribed"
    if in_notes:
        m_nc = STANDALONE_NOTE_CONT_RE.match(right_clean)
        m_mid_c = INLINE_MID_CONT_RE.match(right_clean)
        if m_nc:
            stripped = m_nc.group("prefix")
            right_clean = m_nc.group("rest").lstrip()
        elif m_mid_c and not re.search(r"[.!?:]$", left.rstrip()):
            stripped = f"{m_mid_c.group('head_p').strip()} + (cont.)"
            right_clean = f"{m_mid_c.group('body').strip()} {m_mid_c.group('tail').lstrip()}"
        else:
            m_ic = INLINE_NOTE_CONT_RE.match(right_clean)
            if m_ic:
                pref = m_ic.group("prefix").strip()
                after_pref = right_clean[m_ic.end():].lstrip()
                mid_sentence_left = not re.search(r"[.!?:]$", left.rstrip())
                if "cont" in pref.lower() or mid_sentence_left or (after_pref and (after_pref[0].islower() or after_pref[0] in "–—\"'“(")):
                    stripped = pref
                    right_clean = after_pref

    left_r = left.rstrip()
    w1, w2 = _extract_edge_tokens(left_r, right_clean)

    # 1. Trailing double-hyphen / em-dash (e.g. "face--" + "as")
    if left_r.endswith("--"):
        return f"{left_r}{right_clean}", "keep_double_dash", stripped

    # 2. Trailing single hyphen (split word vs compound vs interrupted em-dash)
    if left_r.endswith("-") and w1 and w2:
        joined_lower = (w1 + w2).lower()
        hyphen_compound = f"{w1}-{w2}".lower()
        j_freq = vocab_freq(joined_lower)
        h_freq = vocab_freq(hyphen_compound)
        # Capitalized right word after hyphen (e.g. "over-" + "Mlle.") is an interrupted clause dash
        if w2[0].isupper():
            return f"{left_r}{right_clean}", "keep_dash_before_cap", stripped
        # If combined unhyphenated form exists far more often (or exclusively) in corpus vocab, de-hyphenate
        if j_freq > 0 and (h_freq == 0 or j_freq >= h_freq * 2):
            return f"{left_r[:-1]}{right_clean}", "dehyphenate_split_word", stripped
        # If first fragment is clearly incomplete and compound not dominant
        if (vocab_freq(w1.lower()) == 0 or len(w1) <= 3) and h_freq == 0:
            if w1.lower() not in COMMON_STANDALONE_WORDS or len(w1) <= 2:
                return f"{left_r[:-1]}{right_clean}", "dehyphenate_fragment", stripped
        # Otherwise both halves are standalone words (e.g. "heavy-handedness", "visit-neither", "here-but")
        return f"{left_r}{right_clean}", "keep_hyphen_compound_or_dash", stripped

    # 3. Check unhyphenated mid-word split:
    # (a) Incomplete word fragment (e.g. "sup" + "posed")
    # (b) Capitalized surname/proper prefix + lowercase suffix (e.g. "Went" + "worth")
    if w1 and w2 and left_r and left_r[-1].isalpha() and right_clean and right_clean[0].islower():
        joined_lower = (w1 + w2).lower()
        j_freq = vocab_freq(joined_lower)
        is_fragment = (
            w1.lower() not in COMMON_STANDALONE_WORDS
            and vocab_freq(w1.lower()) == 0
            and j_freq > 0
        )
        is_short_nonword = (
            len(w1) <= 4
            and w1.lower() not in COMMON_STANDALONE_WORDS
            and j_freq > 0
            and w1.lower() in {"sup", "con", "pre", "pro", "com", "dis", "mis", "sub", "un"}
        )
        is_cap_proper_split = (
            w1[0].isupper()
            and w2[0].islower()
            and j_freq > 0
            and len(w1) >= 3
            and len(w2) >= 3
        )
        if is_fragment or is_short_nonword or is_cap_proper_split:
            return f"{left_r}{right_clean}", "join_unhyphenated_split_word", stripped

    # 4. Normal cross-page mid-sentence / mid-paragraph word boundary -> single space
    return f"{left_r} {right_clean}", "join_with_space", stripped


def _should_merge_across_break(
    left_block: Block,
    right_block: Block,
    in_notes: bool = False,
) -> bool:
    """
    Determine whether ``left_block`` was interrupted mid-paragraph by a pagination marker
    (as opposed to ending cleanly before a genuine new paragraph or heading).
    """
    if left_block.kind in ("heading", "hr") or right_block.kind in ("heading", "hr", "center"):
        return False

    lt = left_block.text.rstrip()
    rt = right_block.text.lstrip()
    if not lt or not rt:
        return False

    if in_notes:
        if NEW_NOTE_ENTRY_RE.match(rt):
            return False
        if STANDALONE_NOTE_CONT_RE.match(rt) or INLINE_MID_CONT_RE.match(rt):
            return True
        m_ic = INLINE_NOTE_CONT_RE.match(rt)
        if m_ic:
            pref = m_ic.group("prefix").strip()
            after_pref = rt[m_ic.end():].lstrip()
            mid_sentence_left = not re.search(r"[.!?:]$", lt)
            if "cont" in pref.lower() or (after_pref and (after_pref[0].islower() or after_pref[0] in "–—\"'“(")) or (mid_sentence_left and bool(after_pref)):
                return True

    # Trailing hyphenated word break or inline continuation
    if lt.endswith("-"):
        return True

    # If left ends with sentence punctuation (including quotes/parens/superscript notes), only merge if right starts lowercase
    if re.search(r"[.!?](?:<sup>[^<]+</sup>|[\"'”’\)\]\d\*])*$", lt):
        if rt[0].islower():
            return True
        return False

    # Left lacks sentence-ending punctuation (mid-clause/mid-sentence) -> merge unless right looks like a list/note
    if lt[-1].isalpha() or lt[-1] in (",", ";", ":", "—", "–", "(", "[", "“", '"'):
        return True

    return False


def repair_blocks(
    blocks: list[Block],
    known_vocab: set[str] | dict[str, int],
    volume: int,
    chapter_id: str,
    strip_titles: tuple[str, ...] = (),
) -> tuple[list[Block], list[BoundaryEvent]]:
    """
    Clean pagination markers (``#``, page_break blocks, repeated running headers)
    and reconstruct split words/sentences across a sequence of Blocks.
    """
    events: list[BoundaryEvent] = []
    # First normalize inline '#' markers that sit at ends/starts of non-empty blocks
    expanded: list[Block] = []
    for blk in blocks:
        if blk.kind == "page_break" or blk.text.strip() == "#":
            expanded.append(Block(kind="page_break", text="#", raw_index=blk.raw_index))
            continue

        txt = blk.text
        # Preserve legitimate Markdown heading prefixes (e.g. "## Section")
        if blk.kind == "heading" or re.match(r"^#{1,6}\s+\S", txt):
            expanded.append(blk)
            continue

        # Strip exact Spine/Running Title duplicates when marked for stripping (e.g. "New Discoveries 3")
        if strip_titles and txt.strip() in strip_titles:
            events.append(BoundaryEvent(
                volume=volume,
                chapter_id=chapter_id,
                event_type="repeated_header",
                decision="strip_spine_title",
                left_excerpt="",
                right_excerpt=txt.strip()[:80],
                repaired_excerpt="",
            ))
            continue

        # Leading or trailing '#' inside text block (e.g. "Rhode-#" or "#by Mrs. Woods" or "grateful  #")
        if "#" in txt:
            # Handle trailing '#'
            m_trail = re.match(r"^(.*?)\s*#\s*$", txt)
            m_lead = re.match(r"^\s*#\s*(.+)$", txt)
            m_mid = re.match(r"^(.+?)\s*#\s*(.+)$", txt)
            if m_trail:
                left_t = m_trail.group(1)
                if left_t.strip():
                    expanded.append(Block(kind=blk.kind, text=left_t, level=blk.level, raw_index=blk.raw_index))
                expanded.append(Block(kind="page_break", text="#", raw_index=blk.raw_index))
                continue
            elif m_lead:
                expanded.append(Block(kind="page_break", text="#", raw_index=blk.raw_index))
                rest = m_lead.group(1)
                if rest.strip():
                    expanded.append(Block(kind=blk.kind, text=rest, level=blk.level, raw_index=blk.raw_index))
                continue
            elif m_mid:
                left_t, right_t = m_mid.group(1), m_mid.group(2)
                joined, decision, _ = resolve_split_join(left_t, right_t, known_vocab)
                events.append(BoundaryEvent(
                    volume=volume,
                    chapter_id=chapter_id,
                    event_type="inline_hash",
                    decision=decision,
                    left_excerpt=left_t[-40:],
                    right_excerpt=right_t[:40],
                    repaired_excerpt=joined[-80:],
                ))
                expanded.append(Block(kind=blk.kind, text=joined, level=blk.level, raw_index=blk.raw_index))
                continue

        expanded.append(blk)

    # Second pass: resolve page_break blocks between adjacent content blocks
    out: list[Block] = []
    in_notes = False
    i = 0
    n = len(expanded)
    while i < n:
        cur = expanded[i]
        if re.match(r"^(?:NOTES?\s+FOR\s+.+|Notes|Note\s+for\s+Prologue|endnotes)$", cur.text.strip(), re.I) and len(cur.text.strip()) < 80:
            in_notes = True
            cur = Block(kind="heading", text=cur.text, level=2, raw_index=cur.raw_index)

        if cur.kind != "page_break":
            # Drop repeated "Page Symbol Note" header if it appears inside notes
            if REPEATED_HEADER_RE.match(cur.text.strip()):
                events.append(BoundaryEvent(
                    volume=volume,
                    chapter_id=chapter_id,
                    event_type="repeated_header",
                    decision="strip_running_header",
                    left_excerpt="",
                    right_excerpt=cur.text.strip()[:80],
                    repaired_excerpt="",
                ))
                i += 1
                continue

            # Repair unmarked note-continuation BEFORE stripping "(cont)" from cur.text so p. 483 (cont) preserves its cont signal
            if out and in_notes and _should_merge_across_break(out[-1], cur, in_notes=True):
                rt_s = cur.text.lstrip()
                lt_s = out[-1].text.rstrip()
                is_mid_sentence_wrap = bool(lt_s and lt_s[-1].isalpha() and rt_s and rt_s[0].islower() and not NEW_NOTE_ENTRY_RE.match(rt_s))
                if (
                    (is_mid_sentence_wrap
                     or STANDALONE_NOTE_CONT_RE.match(rt_s) or INLINE_MID_CONT_RE.match(rt_s)
                     or re.match(r"^(?:[Pp][·.]?\s*\d(?:[\doO ]{0,4}\d)?\s*\(?contd?\.?\)?|\(\s*contd?\.?\s*\))", rt_s, re.I)
                     or (INLINE_NOTE_CONT_RE.match(rt_s) and not re.search(r"[.!?:]$", lt_s)))
                    and not re.search(r"\(\s*contd?\.?\s*\)\s*:", rt_s, re.I)
                    and not NEW_NOTE_ENTRY_RE.match(rt_s)
                ):
                    joined, decision, stripped = resolve_split_join(lt_s, rt_s, known_vocab, in_notes=True)
                    joined = _clean_inline_note_leaks(joined)
                    events.append(BoundaryEvent(
                        volume=volume,
                        chapter_id=chapter_id,
                        event_type="unmarked_note_cont_join",
                        decision=decision if not stripped else f"{decision}+strip({stripped})",
                        left_excerpt=lt_s[-45:],
                        right_excerpt=rt_s[:45],
                        repaired_excerpt=joined[max(0, len(lt_s) - 45) : len(lt_s) + 50],
                    ))
                    out[-1] = Block(kind=out[-1].kind, text=joined, level=out[-1].level, raw_index=out[-1].raw_index)
                    i += 1
                    continue

            # Clean inline mid-word / mid-sentence gutter "(cont.)" / "(contd)" / "P· 75" tags inside standalone Notes
            if in_notes:
                fixed_txt = _clean_inline_note_leaks(cur.text)
                if fixed_txt != cur.text:
                    events.append(BoundaryEvent(
                        volume=volume,
                        chapter_id=chapter_id,
                        event_type="inline_note_cont_clean",
                        decision="strip_inline_cont_marker",
                        left_excerpt=cur.text[:45],
                        right_excerpt="",
                        repaired_excerpt=fixed_txt[:60],
                    ))
                    cur = Block(kind=cur.kind, text=fixed_txt, level=cur.level, raw_index=cur.raw_index)

            if out and out[-1].kind not in ("heading", "hr") and cur.kind not in ("heading", "hr"):
                lt_s = out[-1].text.rstrip()
                rt_s = cur.text.lstrip()
                if lt_s.endswith("-") and not lt_s.endswith("--") and rt_s and rt_s[0].islower():
                    w1, w2 = _extract_edge_tokens(lt_s, rt_s)
                    if w1 and w2 and (w1 + w2).lower() in known_vocab and f"{w1}-{w2}".lower() not in known_vocab:
                        joined, decision, _ = resolve_split_join(lt_s, rt_s, known_vocab, in_notes=in_notes)
                        events.append(BoundaryEvent(
                            volume=volume,
                            chapter_id=chapter_id,
                            event_type="unmarked_hyphen_split_join",
                            decision=decision,
                            left_excerpt=lt_s[-45:],
                            right_excerpt=rt_s[:45],
                            repaired_excerpt=joined[max(0, len(lt_s) - 45) : len(lt_s) + 50],
                        ))
                        out[-1] = Block(kind=out[-1].kind, text=joined, level=out[-1].level, raw_index=out[-1].raw_index)
                        i += 1
                        continue

            out.append(cur)
            i += 1
            continue

        # Collapse consecutive page_break blocks & standalone running/note-continuation header lines
        j = i + 1
        while j < n and (
            expanded[j].kind == "page_break"
            or REPEATED_HEADER_RE.match(expanded[j].text.strip())
            or (in_notes and STANDALONE_HEADER_LINE_RE.match(expanded[j].text.strip()))
            or (strip_titles and expanded[j].text.strip() in strip_titles)
        ):
            if expanded[j].kind != "page_break":
                events.append(BoundaryEvent(
                    volume=volume,
                    chapter_id=chapter_id,
                    event_type="repeated_header",
                    decision="strip_header_at_break",
                    left_excerpt=out[-1].text[-40:] if out else "",
                    right_excerpt=expanded[j].text.strip()[:60],
                    repaired_excerpt="",
                ))
            j += 1

        if out and j < n:
            left_blk = out[-1]
            right_blk = expanded[j]
            if _should_merge_across_break(left_blk, right_blk, in_notes=in_notes):
                joined, decision, stripped = resolve_split_join(
                    left_blk.text, right_blk.text, known_vocab, in_notes=in_notes
                )
                # Strip any leftover inline gutter markers on newly merged right portion in Notes
                if in_notes:
                    joined = _clean_inline_note_leaks(joined)
                events.append(BoundaryEvent(
                    volume=volume,
                    chapter_id=chapter_id,
                    event_type="page_break_join",
                    decision=decision if not stripped else f"{decision}+strip({stripped})",
                    left_excerpt=left_blk.text[-45:],
                    right_excerpt=right_blk.text[:45],
                    repaired_excerpt=joined[max(0, len(left_blk.text) - 45) : len(left_blk.text) + 50],
                ))
                out[-1] = Block(kind=left_blk.kind, text=joined, level=left_blk.level, raw_index=left_blk.raw_index)
                i = j + 1
                continue
            else:
                events.append(BoundaryEvent(
                    volume=volume,
                    chapter_id=chapter_id,
                    event_type="page_break_preserve_para",
                    decision="preserve_paragraph_boundary",
                    left_excerpt=left_blk.text[-45:],
                    right_excerpt=right_blk.text[:45],
                    repaired_excerpt="",
                ))
        else:
            events.append(BoundaryEvent(
                volume=volume,
                chapter_id=chapter_id,
                event_type="page_break_edge",
                decision="drop_boundary_marker",
                left_excerpt=out[-1].text[-45:] if out else "",
                right_excerpt="",
                repaired_excerpt="",
            ))

        i = j

    return out, events
