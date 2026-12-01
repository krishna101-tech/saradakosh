**REPORT BY ANTI-GRAVITY**

## 1. Provisional Acquisition Summary

Pursuant to **SARADAKOSH — ACQUISITION AUTHORIZATION**, both authorized Bengali works have been provisionally acquired from the RKMVU curated HTML editions without OCR or silent textual reconstruction, staged, synced to Google Drive in flat folder structures, indexed into `sk-structure.json` for Books Lens, and independently audited.

| Book | Original Title | Source URL | Destination Folder | Files | Words | Bengali Chars | Footnotes | Books Lens Nodes | Audit Status |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| **Ma Sarada Life** | শ্রীমা সারদা দেবী (Swami Gambhirananda) | `https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html` | `G:\My Drive\Blog\Sources\Saradakosh\Ma Sarada Life` | `37` | `122,585` | `667,653` (`99.99%`) | `82` | `45` | **PASS** (provisional) |
| **Ma Sarada Mayer Katha** | শ্রীশ্রীমায়ের কথা — অখণ্ড (Parts 1 & 2) | `https://cs.rkmvu.ac.in/~tamal/sarada/mayer_katha.html` | `G:\My Drive\Blog\Sources\Saradakosh\Ma Sarada Mayer Katha` | `23` | `127,507` | `602,744` (`100.04%`) | `64` | `135` | **PASS** (provisional) |
| **Combined Total** | — | — | — | **`60`** | **`250,092`** | **`1,270,397`** | **`146`** | **`180`** | **PASS** |

---

## 2. Book 1 — Ma Sarada Life (`শ্রীমা সারদা দেবী`)

- **Edition:** 9th Edition (`নবম সংস্করণের নিবেদন`, Chaitra 1410 BS / 2004 CE; Udbodhan Karyalaya; RKMVU AI-assisted HTML).
- **Filename Convention (`NN Romanized Bengali Chapter Title.md`):**
  - Introductory material (`00-1`..`00-3`): `00-1 Granthakarer Nibedan.md`, `00-2 Prakasaker Nibedan.md`, `00-3 Nabam Sanskaraner Nibedan.md`.
  - Main chapters (`01`..`32`): `01 Abataranika.md` through `32 Lilasambaran.md`.
  - Appendices (`33`..`34`): `33 Parisishta Ghatana-Panjika.md`, `34 Parisishta Parichay-Patrika.md`.
- **Structural & Acquisition Manifests:**
  - `G:\My Drive\Blog\Sources\Saradakosh\Ma Sarada Life\sk-structure.json` (`structure:book:ma-sarada-life`, `language: "bn"`, `order: 3`, `37` documents, `45` nodes).
  - `ma_sarada_work/manifests/ma_sarada_life_manifest.json` (chapter numbers, original Bengali titles, Romanized filenames, source edition/page ranges, word/char/Bengali-char counts, SHA-256 checksums, and per-chapter uncertainties).
- **Recorded Discrepancies & Missing Material (NOT silently corrected or reconstructed):**
  1. **Missing pp. 401–424 (`34 Parisishta Parichay-Patrika.md`):** Truncated mid-sentence on printed p. `৪০১` inside `(১) ভানুপিসি` (`...তখন ঠাকুর`); omits remainder of `(১) ভানুপিসি` (pp. 401–404), `(২) মৃগেন্দ্রের মা` (p. 405), `গ্রন্থের উপাদান` (p. 406), `শ্রীমায়ের জন্মকুণ্ডলী` (p. 407), `শ্রীমায়ের পিতৃকুলের বংশতালিকা` (p. 408), and `নির্ঘণ্ট` (pp. 409–424).
  2. **Body/Footnote Collisions (7 pages):** Printed pages `45` (`05 Debir Bodhan.md`), `47` (`06 Daibadhina.md`), `77` (`09 Praner Tan.md`), `93` (`11 Bharsamarpan.md`), `180` (`19 Swami Saradananda.md`), `201` (`21 Drishtikon.md`), and `303` (`27 Bhaktajanani.md`); plus p. 9 inline footnote in `02 Shaktipith.md` and p. 14 trailing `২` in `03 Abirbhava.md`.
  3. **Chronology & Preface AI-OCR Defects:** `33 Parisishta Ghatana-Panjika.md` retains source defects (`২৪ জ্যৈষ্ঠ, ১৮৭৯` vs `১২৭৯`; `হত্যা` vs `হত্যে`; `শাওড়ির` vs `শাশুড়ীর`; `ব্রিস্টাব` vs `খ্রিস্টাব্দ`; shifted table rows); `00-1` has `বাঞ্ছেনিপুণ্য` (`বাঙ্‌নৈপুণ্য`) and trailing `(8)`; `00-3` has spurious `চৈত্র ১৩০১` alongside `চৈত্র, ১৪১০`.

---

## 3. Book 2 — Ma Sarada Mayer Katha (`শ্রীশ্রীমায়ের কথা — অখণ্ড`)

- **Edition:** Bengali Akhanda Edition (Parts 1 & 2, Udbodhan Karyalaya; RKMVU AI-assisted HTML).
- **Filename Convention (`P-NN Romanized Bengali Chapter Title.md`, flat folder):**
  - **Part 1 (`প্রথম ভাগ`, 16 files):** `1-00-1 Prakasaker Nibedan.md`, `1-00-2 Parichay.md`, `1-00-3 Saradamani Debi.md`, and narrators `1-01 Sarayubala.md` through `1-13 Swami Shantananda.md`.
  - **Part 2 (`দ্বিতীয় ভাগ`, 7 files):** `2-00-1 Prakasaker Nibedan.md`, `2-00-2 Chaturtha Sanskaraner Nibedan.md`, `2-01 Sri Sri Mayer Jibani.md`, `2-02 Sri Sri Mayer Koshthi.md`, `2-03 Swami Arupananda.md`, `2-04 Swami Ishanananda.md`, `2-05 Anyanya Kathakgan.md` (containing narrators `(৩)`–`(২৫)` ending at `—শ্রীমতী ক্ষীরোদবালা রায়, সিলেট`).
- **Structural & Acquisition Manifests:**
  - `G:\My Drive\Blog\Sources\Saradakosh\Ma Sarada Mayer Katha\sk-structure.json` (`structure:book:ma-sarada-mayer-katha`, `language: "bn"`, `order: 4`, `23` documents, `135` nodes).
  - `ma_sarada_work/manifests/ma_sarada_mayer_katha_manifest.json`.
- **Recorded Discrepancies & Missing Material (NOT silently corrected or reconstructed):**
  1. **Missing Frontmatter Page (`1-00-2 Parichay.md`):** Starts on frontmatter page `(২)` (`দাম্পত্যপ্রেম...`); page `(১)` is absent in the RKMVU HTML source.
  2. **Body/Footnote Collisions & Source Artifacts:** Footnote bleed/duplications in `1-00-3 Saradamani Debi.md` (`c[9]`), `2-03 Swami Arupananda.md` (`c[209]`), and `2-04 Swami Ishanananda.md` (`c[297]`); OCR placeholder `'There is no text in this image.'` skipped in `c[244]`; inline duplicated page header `'প্রামায়ের কথা ২৯৭'` in `2-05 Anyanya Kathakgan.md`; occasional AI-OCR typos (e.g., `৩২ আষাঢ়`, `আক্ষীয়াটি`, `অসমথ`, `বাঁয়া`).

---

## 4. Verification & Books Lens Integration

- **No-OCR Compliance:** Zero OCR or vision transcription was performed for either acquisition.
- **Automated Completeness Audit (`scripts/verify_both_corpora.py` → `reports/completeness_audit.json`):**
  - `overall_pass: true`
  - `0` missing files, `0` extra files, `0` subfolders, `0` SHA-256 mismatches across all `60` Markdown files between `stage_*`, acquisition manifests, and Google Drive destinations.
  - `0` filename issues (100% ASCII Romanized Bengali), `0` Unicode/NFC/HTML-entity issues, `0` `sk:node` annotations, `100%` single-H1 structure compliance.
- **Books Lens Indexing (`scripts/sync_and_prepare_books_lens.py` → `reports/sync_and_books_lens_audit.json`):**
  - Both `sk-structure.json` manifests generated via `C:\saradakosh-experimental\reader\prepare.py` and verified with isolated `IndexService` + `RetrievalEngine` (`state: "ready"`, `60` documents, `180` nodes, both books present in Books Lens navigation).

---

## 5. Repository & Review Status

- **Worktree & Branch:** `C:\Saradakosh antigravity\.worktrees\ma-sarada-life` on `antigravity/ma-sarada-life` (off `origin/main` `a7f5ce5`; dirty main checkout untouched).
- **Status:** **`REVIEW_READY`** — awaiting independent verification before merging to `main`.
