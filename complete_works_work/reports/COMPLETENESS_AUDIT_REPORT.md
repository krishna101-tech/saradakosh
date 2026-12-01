# Saradakosh — Complete Works of Swami Vivekananda
## Acquisition, Conversion, Verification & Completeness Audit Report

- **Canonical Authority:** *The Complete Works of Swami Vivekananda* — Nine-volume Mayavati Memorial Edition (Advaita Ashrama; reference printings via authorized 2020 eBook: Vols. 1–8 First Subsidized Edition Jan 1989; Vol. 9 2nd reprint Aug 1999; ASIN `B004NIFSQ6`)
- **Destination Folder (Google Drive flat corpus):** `G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works` (Drive ID: `1JKx8ZqI5XHRMfTOnkP0sNPSnPbbTuET2`)
- **Total Corpus Scope:** `9` volumes, `63` series, `1,449` chapter Markdown files (`01` through `09`)
- **Total Words / Characters / Bytes:** `1,542,689` Markdown words | `8,447,328` characters | `8,539,043` UTF-8 bytes across `1,449` files

---

## 1. Source Hierarchy & Acquisition Assessment

1. **Priority 1 — Official Digital Publications (`https://publications.rkmm.org/`):**
   - Redirected to `https://englishbooks.rkmm.org/s/tsv/m/the-complete-works-of-swami-vivekananda` (Zoho Learn SPA web reader; `© Ramakrishna Math & Mission Publications. All Rights Reserved.`).
   - Interactive browser-rendered reader without downloadable bulk machine-readable text (unauthenticated JSON API probes returned `URL_RULE_NOT_CONFIGURED`). Technical restrictions were respected without bypassing.
2. **Priority 2 — Official Publisher (`https://advaitaashrama.org/`, `https://shop.advaitaashrama.org/`, Authorized eBook):**
   - Publisher public webstore endpoints returned HTTP 403 to automated HTTP clients.
   - However, the owner's authorized Advaita Ashrama 2020 9+1 Volume EPUB in Google Drive (`TMS ebooks/(Hinduism) Swami Vivekananda - The Complete Works of Swami Vivekananda (Total 9+1 Volumes)-Advaita Ashrama (2020).epub`, Drive ID `17-4rI9F1VDfLN-JV2ws3-FzfLfk-9ZrE`) was inspected and used for two authoritative roles:
     - Extraction of **21 canonical units absent from the RV web edition**: `20` Editorial Frontmatter units (`Publisher's Note`, `Prefaces`, `Acknowledgement and Abbreviation` across Vols. 1, 2, 3, 5, 6, 7, 8, 9) plus `09-10-003 Appendix III - Index to the Sources of Swami Vivekananda's Letters in Vol. 9.md`.
     - Independent chapter-by-chapter textual verification across all 9 volumes (`05_canonical_epub_audit.py`). (Note: The EPUB explicitly notes that Devanagari passages are bitmap images in the EPUB and cites `www.ramakrishnavivekananda.info` for full Unicode web text; additionally, Vol. 10 / `Unpublished` was excluded because canonical scope is strictly the 9-volume Mayavati Memorial Edition.)
3. **Priority 3 — Machine-Readable Principal Extraction Source (`ramakrishnavivekananda.info`):**
   - Used for all `1,428` body/letter/lecture/appendix units (`1432` cached RV HTML URLs, `0` download failures, preserving Unicode Devanagari — `35,775` characters — footnotes, verses, and tables).
   - Index reconciliation fixes applied cleanly against RV volume/series `_contents.htm` pages:
     - Corrected 13 broken/duplicate hyperlinks in `master_index.htm` (1 in Vol. 6 Epistles, 12 in Vol. 9).
     - Restored `03-04-003 The Naturalness of Bhakti-Yoga and its Central Secret.md` (present in `vol3_contents.htm` and printed Mayavati Vol. 3, omitted from `master_index.htm`).
     - Retained Vol. 7 `pns_xxxi.htm` and the `16` `Notes of Class Talks and Lectures` units listed in `master_index.htm`.
     - Split Vol. 9 `Conversations and Interviews` into its `15` individual canonical units (`09-06-001` through `09-06-015`).
     - Merged multi-page HTML units into single canonical Markdown files (`09-10-001 Appendix I`, `09-10-002 Appendix II`, `09-09` multi-page newspaper reports).
4. **Priority 4 — Independent Cross-Checks:**
   - Local Drive PDF `SWAMI-VIVEKANANDA-COMPLETE-WORKS-Vol-1.pdf` was inspected and confirmed to be derived from `ramakrishnavivekananda.info`, so it was excluded as an independent witness in favor of the Advaita Ashrama 2020 EPUB.
   - `wisdomlib.org` returned HTTP 403 Forbidden.
   - **English Wikisource (`en.wikisource.org`)** was queried via the MediaWiki API (`07_wikisource_spotcheck.py`) to spot-check edge items (`01-02-003 Paper on Hinduism.md`, `03-04-003 The Naturalness of Bhakti-Yoga and its Central Secret.md`, `09-05-007 One Circle More.md`).

---

## 2. Deleted Experimental Files & Obsolete Registry References

1. **Deleted from `G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works`** (`00_delete_experimental.py`, archived in `reports/deleted_experimental_files.json`):
   - `1-01-010 Response to Welcome.md` (`4,312` bytes, SHA-256 `986bc095...`, `6` `sk:node` annotations, root node `d04-n001`, date `1893091110`, declared `b:cw/010`)
   - `1-01-020 Why We Disagree.md` (`3,496` bytes, SHA-256 `c61741d4...`, `6` `sk:node` annotations, root node `d05-n001`, date `1893091510`, declared `b:cw/020`)
   - `1-01-030 Paper on Hinduism.md` (`34,024` bytes, SHA-256 `09d8ab1f...`, `24` `sk:node` annotations, root node `d06-n001`, date `1893091910`, declared `b:cw/030`)
2. **All three chapters re-acquired cleanly from RV HTML:**
   - `01-02-001 Response to Welcome.md`
   - `01-02-002 Why We Disagree.md`
   - `01-02-003 Paper on Hinduism.md`
   (Series `01-01` contains Vol. 1 `Editorial Frontmatter` (`01-01-001`..`005`); `Addresses at The Parliament of Religions` begins at Series `01-02`.)
3. **Obsolete references reported (NOT modified externally per workspace/registry rules):**
   - `G:\My Drive\Blog\Sources\Saradakosh\parameter-registry.json` retains experimental entries `b:cw`, `b:cw/010`, `b:cw/020`, `b:cw/030` (`order: 1`). Verified via Books Lens `RetrievalEngine` (`08_prepare_books_lens.py`) that each of `b:cw`, `b:cw/010`, `b:cw/020`, `b:cw/030` now matches `0` passages and is automatically omitted from `engine.navigation()`. Recommend future cleanup of `b:cw*` from `parameter-registry.json` when Saradakosh parameter registry maintenance is scheduled.
   - No other Markdown or configuration files in `G:\My Drive\Blog\Sources\Saradakosh` referenced `b:cw` or `d04-` / `d05-` / `d06-`.

---

## 3. Volume-Wise Corpus & Verification Summary

| Volume | Series | Chapters | RV HTML | EPUB Editorial/App | Words | Canonical Match | Verified With Notes | Unmatched |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Volume 1 | 5 | 55 | 51 | 4 | 171,459 | 55 | 0 | 0 |
| Volume 2 | 8 | 53 | 52 | 1 | 178,377 | 53 | 0 | 0 |
| Volume 3 | 7 | 71 | 69 | 2 | 183,660 | 71 | 0 | 0 |
| Volume 4 | 6 | 64 | 64 | 0 | 162,753 | 64 | 0 | 0 |
| Volume 5 | 8 | 182 | 179 | 3 | 164,281 | 182 | 0 | 0 |
| Volume 6 | 6 | 230 | 228 | 2 | 162,599 | 229 | 1 | 0 |
| Volume 7 | 6 | 157 | 153 | 4 | 167,319 | 155 | 2 | 0 |
| Volume 8 | 7 | 261 | 259 | 2 | 157,654 | 261 | 0 | 0 |
| Volume 9 | 10 | 376 | 373 | 3 | 194,587 | 348 | 28 | 0 |
| **Total** | **63** | **1,449** | **1,428** | **21** | **1,542,689** | **1,418** | **31** | **0** |

---

## 4. Naming & Windows Filename Conventions

- Strict pattern `VV-SS-CCC Chapter Name.md` (1-based sequential chapter numbering within each series; series reset at `01` per volume; chapter numbers reset at `001` per series).
- **Letters convention:** Preserved original Roman numeral and addressee/opening salutation directly from the canonical TOC/source (`VV-SS-CCC <RomanNumeral> <Recipient_or_Opening>.md`, e.g., `05-02-001 Note.md`, `05-02-002 I Fakir.md`, `06-05-001 I Sir.md`, `09-02-001 I Sir.md`). Note that editorial Notes at the start of an epistle series precede Letter `I`, so Chapter `002` corresponds to Roman numeral `I`, etc.
- **Minimal Windows filename sanitization (`34` filenames):** `:` -> ` -`, `?` stripped, `"` -> `'`, trailing `.` trimmed (`XXIX G. G.`). Exact original chapter titles are preserved verbatim inside `manifests/cw_manifest.json`.

---

## 5. Verification Audits (A–L) & Discrepancy Notes

1. **Automated Audits (`04_verify_corpus.py` -> `reports/completeness_audit.json`):**
   - **Volume audit:** PASS (`[1..9]`)
   - **Series audit:** PASS (`0` series numbering gaps across all `63` series)
   - **Chapter audit:** PASS (`1449/1449`, `0` missing, `0` extra, `0` numbering gaps)
   - **Word fidelity audit:** PASS (`1,542,689` MD words, `8,447,328` chars, `0` failures)
   - **Truncation audit:** PASS (`0` issues)
   - **Footnote audit:** PASS (`0` issues; converted to Markdown `[^N]` definitions)
   - **Unicode audit:** PASS (`35,775` Devanagari chars preserved in NFC, `0` encoding issues)
   - **Duplicate audit:** PASS (`0` duplicate content groups; unique `chapter_id` and `filename`)
   - **Filename & Books Lens structure audit:** PASS (`0` issues; every chapter starts with single H1 `# ...`)
2. **Independent Canonical Audit vs. Advaita Ashrama 2020 EPUB (`05_canonical_epub_audit.py` -> `reports/canonical_discrepancies.json`):**
   - `1,418` exact/high-similarity matches; `31` verified with documented notes; `0` unmatched.
   - Documented discrepancies (`28` flagged + `3` RV-only/facsimile units = `31`):
     - **3 letters merged inside single EPUB NCX sections:** `07-06-034 XXXIII Sister.md` (inside EPUB `7.5.32`), `09-02-104 CIV Gentlemen.md` (inside EPUB `9.1.103`), `09-02-107 CVII Ram Ram.md` (inside EPUB `9.1.106`). Full text verified present inside the preceding EPUB section; RV separate chapter split preserved to match numbered letter sequence.
     - **6 Volume 6/9 letter & poem annotation formatting differences:** `06-05-147`, `09-02-068`, `09-02-093`, `09-02-106`, `09-02-142` (EPUB moves editorial commentary to volume endnotes while RV prints notes inline), plus `09-05-007 One Circle More.md` (RV includes handwritten draft variant lines).
     - **17 Vol. 9 newspaper reports partial 10-word window matches (`1/3` or `2/3`):** Due to inline `[sic]` / bracketed editorial interpolations and minor OCR/punctuation differences between printings.
     - **3 RV-specific / EPUB-omitted units:** `09-05-008 Facsimile of One Circle More.md` (RV facsimile transcription), `09-10-001 Appendix I`, and `09-10-002 Appendix II` (omitted from Kindle EPUB per EPUB Note 5(f) referencing RV Appendices).
     - **Edition / web-note observations:** `01-01-005 Introduction.md` prints `(Now in nine volumes — Ed.)` on RV vs. `(Now in eight volumes — Ed.)` in 1989 EPUB Vol. 1; `01-02-003 Paper on Hinduism.md` preserves RV's `Note from devotee` (Sister Gargi note; absent in Wikisource/1989 print per `wikisource_spotcheck.json`).
3. **Destination Live Sync & Hash Audit (`06_sync_and_verify_dest.py` -> `reports/destination_audit.json`):**
   - `1,449/1,449` `.md` files present in `G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works`, `0` subfolders, `0` hash mismatches, obsolete experimental files confirmed absent, non-Markdown items strictly `["desktop.ini", "sk-structure.json"]`, `1,542,689` total words, `8,539,043` bytes, `pass: true`.
4. **Books Lens Integration & Schema Note (`08_prepare_books_lens.py` -> `reports/books_lens_audit.json`):**
   - Generated and validated `G:\My Drive\Blog\Sources\Saradakosh\Vivekananda Complete Works\sk-structure.json` using `C:\saradakosh-experimental\reader\prepare.py` (`1,449` documents, `1,674` nodes, isolated SQLite `IndexService` status `ready`, `retrieval_cw_book_passages: 1,674`).
   - Note on full-root `reader.prepare`: Running un-filtered `reader.prepare` over `G:\My Drive\Blog\Sources\Saradakosh` stops on `Ramakrishna Kathamrit/0-001 ভূমিকা.md` because `Ramakrishna Kathamrit` is a pre-existing plain-Markdown folder lacking `sk-structure.json`; `08_prepare_books_lens.py` therefore validated across all prepared/annotated corpus folders (`Ma Sarada Life`, `Ramakrishna Lilaprasanga`, `Vivekananda Complete Works`, `Vivekananda Life`).
   - **Architecture gap for future Saradakosh Books Lens work:** `sk-structure.json` currently represents a 2-level hierarchy (`Book -> Document/Chapter`). Reconstructing the `Volume -> Series -> Chapter` tree natively in Books Lens UI/navigation will require extending `reader/prepare.py` & `reader/corpus.py` (or adding an optional hierarchical series manifest reader consuming `manifests/cw_manifest.json`).
