import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
MANIFESTS_DIR = WORK_ROOT / "manifests"
REPORTS_DIR = WORK_ROOT / "reports"
SOURCES_DIR = WORK_ROOT / "sources"
CORPUS_DIR = Path(r"G:\My Drive\Blog\Sources\Saradakosh")

MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def audit_rkmvu_sarada() -> dict:
    html_path = SOURCES_DIR / "rkmvu_sarada.html"
    html = html_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    pages = soup.select(".page-body-container")

    # Disclaimer
    disc_text = ""
    for el in soup.find_all("p"):
        t = el.get_text(" ", strip=True)
        if "generated with the assistance of AI" in t:
            disc_text = " ".join(t.split())
            break

    # TOC items from container[3] (printed TOC)
    toc_text = pages[3].get_text("\n", strip=True) if len(pages) > 3 else ""

    # Chapter audit (containers 4..405)
    chapters = []
    cur = None
    for idx in range(4, len(pages)):
        pg = pages[idx]
        h2 = pg.find("h2", id=True)
        if h2:
            if cur:
                chapters.append(cur)
            cur = {
                "id": h2["id"],
                "title": h2.get_text(" ", strip=True),
                "start_container": idx,
                "end_container": idx,
                "container_count": 0,
                "words": 0,
                "footnotes": 0,
                "tables": 0,
                "ending_snippet": "",
            }
        if cur:
            cur["end_container"] = idx
            cur["container_count"] += 1
            txt = pg.get_text(" ", strip=True)
            cur["words"] += len(txt.split())
            cur["footnotes"] += len(pg.select(".footnote"))
            cur["tables"] += len(pg.select(".table"))
            if txt:
                cur["ending_snippet"] = txt[-80:]
    if cur:
        chapters.append(cur)

    # Duplicate/scrambled footnote check
    dup_footnotes = []
    for idx, pg in enumerate(pages):
        fns = pg.select(".footnote")
        if not fns:
            continue
        paras = [p for p in pg.select("p.paragraph") if not p.find_parent(class_="footnote")]
        last_p = paras[-1].get_text(" ", strip=True) if paras else ""
        for fn in fns:
            fnt = fn.get_text(" ", strip=True)
            if fnt[:20] in last_p:
                dup_footnotes.append({
                    "container": idx,
                    "approx_printed_page": idx - 3,
                    "para_tail": last_p[-120:],
                    "footnote_head": fnt[:120],
                })

    # Specific verified errors
    full_text = soup.get_text("\n")
    verified_defects = [
        {"location": "fm-1 (গ্রন্থকারের নিবেদন)", "observed": "বাঞ্ছেনিপুণ্য", "expected_from_print": "বাঙ্‌নৈপুণ্য"},
        {"location": "fm-3 (নবম সংস্করণের নিবেদন)", "observed": "চৈত্র ১৩০১ / চৈত্র, ১৪১০", "expected_from_print": "Editorial/OCR date corruption in 9th edition preface"},
        {"location": "ap-1 (ঘটনা-পঞ্জিকা p.396)", "observed": "২৪ জ্যৈষ্ঠ, ১৮৭৯", "expected_from_print": "২৪ জ্যৈষ্ঠ, ১২৭৯ (off by 600 years)"},
        {"location": "ap-1 (ঘটনা-পঞ্জিকা p.396)", "observed": "সিংহবাহিনী-মন্দিরে হত্যা", "expected_from_print": "সিংহবাহিনী-মন্দিরে হত্যে"},
        {"location": "ap-1 (ঘটনা-পঞ্জিকা p.396)", "observed": "শাওড়ির গঙ্গাপ্রাপ্তি", "expected_from_print": "শাশুড়ীর গঙ্গাপ্রাপ্তি"},
        {"location": "ap-1 (ঘটনা-পঞ্জিকা p.397)", "observed": "ঘটনা ব্রিস্টাব বঙ্গাব্দ", "expected_from_print": "ঘটনা খ্রিস্টাব্দ বঙ্গাব্দ"},
        {"location": "ap-2 (পরিশিষ্ট পরিচয়-পত্রিকা p.401)", "observed": "Truncated mid-sentence at '...তখন ঠাকুর'", "expected_from_print": "Remainder of (১) ভানুপিসি (pp.401-404), (২) মৃগেন্দ্রের মা (p.405), গ্রন্থের উপাদান (p.406), জন্মকুণ্ডলী (p.407), বংশতালিকা (p.408), নির্ঘণ্ট (pp.409-424)"},
    ]

    return {
        "source_url": "https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html",
        "html_bytes": len(html.encode("utf-8")),
        "total_page_containers": len(pages),
        "edition_claimed_in_text": "9th Edition (নবম সংস্করণের নিবেদন, Chaitra 1410 BS / 2004 CE; Udbodhan Karyalaya)",
        "editorial_disclaimer": disc_text,
        "chapters_parsed": len(chapters),
        "main_chapters_count": sum(1 for c in chapters if c["id"].startswith("ch-")),
        "appendix_units_count": sum(1 for c in chapters if c["id"].startswith("ap-")),
        "total_body_words": sum(c["words"] for c in chapters),
        "total_footnotes_div": len(soup.select(".footnote")),
        "duplicate_or_scrambled_footnote_pages": dup_footnotes,
        "verified_defects_sample": verified_defects,
        "missing_sections": [
            "(১) ভানুপিসি — remainder (pp. 401–404)",
            "(২) মৃগেন্দ্রের মা (p. 405)",
            "গ্রন্থের উপাদান (p. 406)",
            "শ্রীমায়ের জন্মকুণ্ডলী (p. 407)",
            "শ্রীমায়ের পিতৃকুলের বংশতালিকা (p. 408)",
            "নির্ঘণ্ট / Index (pp. 409–424)",
        ],
        "chapters": chapters,
    }


def build_register(sarada_audit: dict) -> list[dict]:
    sec4 = {item["url"]: item for item in json.loads((MANIFESTS_DIR / "section4_url_checks.json").read_text(encoding="utf-8"))}
    existing = {d.name: len(list(d.glob("*.md"))) for d in CORPUS_DIR.iterdir() if d.is_dir()}

    register = [
        # --- Sri Sarada Devi (Primary Task Target & Policy Focus) ---
        {
            "book": "শ্রীমা সারদা দেবী (Swami Gambhirananda)",
            "book_id": 17,
            "required_language": "Bengali",
            "required_volumes": "1 (single volume: 3 prefaces, 32 chapters, 2 appendices, bibliography, horoscope, genealogy, index)",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html (9th ed. AI-assisted HTML); paid commercial digital edition at https://udbodhan.org/product/%E0%A6%B6%E0%A7%8D%E0%A6%B0%E0%A7%80%E0%A6%AE%E0%A6%BE-%E0%A6%B8%E0%A6%BE%E0%A6%B0%E0%A6%A6%E0%A6%BE-%E0%A6%A6%E0%A7%87%E0%A6%AC%E0%A7%80-sri-maa-sarada-devi; scanned PDFs in Drive (01.SrimaSaradadevi.pdf, 1955 2nd ed.) and IA (in.ernet.dli.2015.355765 / 456664)",
            "source_format": "HTML (AI-assisted transcription) / Scanned image PDFs (no reliable text layer) / Paid web reader",
            "completeness": f"PARTIAL on RKMVU HTML: frontmatter + all 32 chapters (pp. 1–396, {sarada_audit['main_chapters_count']} chs) + ঘটনা-পঞ্জিকা (pp. 396–400), but truncated mid-sentence on p. 401 inside (১) ভানুপিসি; missing pp. 401–424 (remainder of ভানুপিসি, মৃগেন্দ্রের মা, গ্রন্থের উপাদান, জন্মকুণ্ডলী, বংশতালিকা, নির্ঘণ্ট).",
            "authenticity": "RKMVU HTML carries explicit AI-assistance disclaimer ('intended only for quick reference... printed edition remains authoritative'); audit found 7 scrambled body/footnote pages (pp. 45, 47, 77, 93, 180, 201, 303), chronology OCR defects (১৮৭৯ vs ১২৭৯, ব্রিস্টাব, হত্যা, শাওড়ির), and preface errors (বাঞ্ছেনিপুণ্য). Drive/IA PDFs are authentic 1955/1959 Udbodhan scans but prohibitively require OCR.",
            "acquisition_permission_status": "RKMVU HTML: public institutional host, no bulk reuse license; Udbodhan digital: commercial restricted (₹250, sign-in required); IA/Drive scans: OCR prohibited by policy.",
            "acquisition_readiness": "PARTIAL DIGITAL TEXT AVAILABLE",
            "outstanding_issues": "Acquisition deferred per Online Text Acquisition Policy (Sections 1, 6, 8). Cannot complete pp. 401–424 or reconstruct defective footnote/chronology pages without prohibited OCR/vision transcription. Requires authorized complete machine-readable text (e.g. Udbodhan/RKMM clearance) or owner decision on partial ingestion."
        },
        {
            "book": "শ্রীশ্রীমায়ের কথা (The Gospel of the Holy Mother — Bengali Akhanda)",
            "book_id": 18,
            "required_language": "Bengali",
            "required_volumes": "1 (Akhanda: Parts 1–2 + Kshirodbala Ray narrative)",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/sarada/mayer_katha.html",
            "source_format": "HTML (AI-assisted transcription)",
            "completeness": "Substantial text (~128,857 words; both parts through final narrative noted in research-001-084)",
            "authenticity": "Carries explicit AI-assisted transcription disclaimer; printed Udbodhan edition remains authoritative",
            "acquisition_permission_status": "RKMVERI institutional reader link only; no bulk redistribution license verified",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Verify chapter/page completeness and error rate of AI-assisted transcription against printed edition without undertaking OCR."
        },
        {
            "book": "Holy Mother Sri Sarada Devi (Swami Gambhirananda — English Reference)",
            "book_id": 17,
            "required_language": "English",
            "required_volumes": "1 (33 chapters + Chronology + Genealogy)",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/holy-mother-sri-sarada-devi/holy-mother-sri-sarada-devi.html",
            "source_format": "HTML (~178,259 words, no AI disclaimer)",
            "completeness": "33 chapters + ending chronology; revision-28 notes final genealogy appears image-based",
            "authenticity": "Sri Ramakrishna Math Chennai English translation hosted on RKMVERI",
            "acquisition_permission_status": "External public reader link only; no reuse license verified",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Image/anchor audit for genealogy and rights clearance pending."
        },
        {
            "book": "The Gospel of the Holy Mother (English Reference)",
            "book_id": 18,
            "required_language": "English",
            "required_volumes": "1",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/the-gospel-of-the-holy-mother/the-gospel-of-the-holy-mother.html ; https://www.celextel.org/sri-sarada-devi/gospel-of-holy-mother-sarada-devi/",
            "source_format": "HTML (RKMVU ~162,277 words, no AI disclaimer; Celextel multi-page HTML)",
            "completeness": "Substantial full text on RKMVU (Sarayubala through final reminiscence per revision-28)",
            "authenticity": "Sri Ramakrishna Math Chennai edition; Celextel acknowledges Chennai Math copyright",
            "acquisition_permission_status": "External public reader links; copyright clearance not established for bulk copying",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Anchor-by-anchor QA and permission verification pending."
        },
        {
            "book": "মায়ের পদপ্রান্তে (Mayer Padaprante)",
            "book_id": 27,
            "required_language": "Bengali",
            "required_volumes": "4 (canonical scope 1–4; modern set has Vol 5)",
            "available_digital_source": "No complete public digital text; private scanned PDFs (Vols 1–4) in Drive TMS folder (0 text layer)",
            "source_format": "Scanned image-only PDFs (private Drive) / Paid publisher print listings",
            "completeness": "0% machine-readable text; Drive PDFs have 0 extracted text characters",
            "authenticity": "Publisher Udbodhan Karyalaya print editions; Vol 4 preface vs catalog count discrepancy unresolved",
            "acquisition_permission_status": "No public digital permission; OCR prohibited by policy",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "Suspended per Online Text Acquisition Policy; awaiting machine-readable authorized text (including Vol 5 investigation separately)."
        },
        {
            "book": "মায়ের চিঠি (Mayer Chithi)",
            "book_id": 26,
            "required_language": "Bengali",
            "required_volumes": "1",
            "available_digital_source": "Paid listings only (udbodhan.org, shop.advaitaashrama.org)",
            "source_format": "Commercial print/paid product only",
            "completeness": "0% free digital text",
            "authenticity": "Official publisher catalog only",
            "acquisition_permission_status": "Commercial paid edition; no free digital permission",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "No complete machine-readable digital edition located."
        },
        {
            "book": "মাতৃদর্শন (Matridarshan)",
            "book_id": 24,
            "required_language": "Bengali",
            "required_volumes": "1",
            "available_digital_source": "Official publisher store listing only (homonym by Jyotish Chandra Roy rejected)",
            "source_format": "Commercial print only",
            "completeness": "0% free digital text",
            "authenticity": "Author/edition disambiguation noted in research-001-084",
            "acquisition_permission_status": "Commercial only",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "No machine-readable digital edition available."
        },
        {
            "book": "মাতৃসান্নিধ্যে (My Blessed Days with Holy Mother)",
            "book_id": 25,
            "required_language": "Bengali",
            "required_volumes": "1",
            "available_digital_source": "Publisher store & audiobook excerpts only",
            "source_format": "Commercial print / audio excerpts",
            "completeness": "0% free digital text",
            "authenticity": "Store catalog only",
            "acquisition_permission_status": "Commercial only",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "No machine-readable digital edition available."
        },
        {
            "book": "শ্রীমা ও জয়রামবাটী / মা ও জয়রামবাটী",
            "book_id": 23,
            "required_language": "Bengali",
            "required_volumes": "1",
            "available_digital_source": "Citations/excerpts only",
            "source_format": "None complete",
            "completeness": "0% full text",
            "authenticity": "N/A",
            "acquisition_permission_status": "None",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "No complete machine-readable digital edition available."
        },
        # --- Sri Ramakrishna ---
        {
            "book": "শ্রীশ্রীরামকৃষ্ণলীলাপ্রসঙ্গ (Bengali original)",
            "book_id": 2,
            "required_language": "Bengali",
            "required_volumes": "5",
            "available_digital_source": "ramakrishnavivekananda.info/banglabooks/lilaprasanga/ ; cs.rkmvu.ac.in/~tamal/lilaprasanga/lilaprasanga.html ; vivekavani.com/lp/ ; shibamoulilahiri.github.io/LilaPrasanga/",
            "source_format": "Unicode HTML",
            "completeness": f"Already acquired into Saradakosh Drive corpus ({existing.get('Ramakrishna Lilaprasanga', 0)} .md files + sk-structure.json)",
            "authenticity": "Cross-verified against RKMVU institutional HTML",
            "acquisition_permission_status": "Acquired in local Saradakosh corpus",
            "acquisition_readiness": "READY FOR ACQUISITION",
            "outstanding_issues": "Already acquired."
        },
        {
            "book": "শ্রীশ্রীরামকৃষ্ণকথামৃত (Bengali original)",
            "book_id": 1,
            "required_language": "Bengali",
            "required_volumes": "5",
            "available_digital_source": "rkmkashi.in/elibrary/ ; rkmlibrary.com/ ; cs.rkmvu.ac.in/~tamal/EssentialBengaliBooks/ ; bn.wikisource.org ; Drive EPUB",
            "source_format": "Unicode HTML / EPUB",
            "completeness": f"Already acquired into Saradakosh Drive corpus ({existing.get('Ramakrishna Kathamrit', 0)} .md files)",
            "authenticity": "Verified in prior Kathamrita workflow",
            "acquisition_permission_status": "Acquired in local Saradakosh corpus",
            "acquisition_readiness": "READY FOR ACQUISITION",
            "outstanding_issues": "Needs sk-structure.json generation in future Books Lens maintenance."
        },
        {
            "book": "শ্রীশ্রীরামকৃষ্ণ-পুঁথি (Akshay Kumar Sen)",
            "book_id": 12,
            "required_language": "Bengali",
            "required_volumes": "1",
            "available_digital_source": "https://www.ramakrishnavivekananda.info/banglabooks/srisriramakrishnapunthi/srkpunthi_contents.htm",
            "source_format": "Unicode HTML",
            "completeness": "Complete TOC & chapters on ramakrishnavivekananda.info (HTTP probe timed out in single 20s check; confirmed in research-001-084)",
            "authenticity": "Author attribution correction noted in research-001-084",
            "acquisition_permission_status": "Public reader HTML; final-chapter & rights audit pending",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Verify HTTP connectivity, final chapters, and reuse status before acquiring."
        },
        # --- Swami Vivekananda ---
        {
            "book": "The Complete Works of Swami Vivekananda",
            "book_id": 32,
            "required_language": "English",
            "required_volumes": "9",
            "available_digital_source": "ramakrishnavivekananda.info/vivekananda/master_index.htm + Drive authorized 2020 Advaita Ashrama EPUB",
            "source_format": "Unicode HTML + EPUB",
            "completeness": f"Already acquired into Saradakosh Drive corpus ({existing.get('Vivekananda Complete Works', 0)} .md files + sk-structure.json)",
            "authenticity": "Verified against Mayavati Memorial Edition (2020 EPUB)",
            "acquisition_permission_status": "Acquired in local Saradakosh corpus",
            "acquisition_readiness": "READY FOR ACQUISITION",
            "outstanding_issues": "Already acquired."
        },
        {
            "book": "বাণী ও রচনা (Bengali Complete Works — 10 Volumes)",
            "book_id": 32,
            "required_language": "Bengali",
            "required_volumes": "10",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/vani_rachana/vol_01.html .. vol_10.html",
            "source_format": "Unicode HTML (10 files, 83k–128k words each; ~1.12M words total; NO AI disclaimer)",
            "completeness": "All 10 volumes returned HTTP 200 (vols 01–10 verified)",
            "authenticity": "Udbodhan Bengali edition hosted on RKMVERI without AI disclaimer",
            "acquisition_permission_status": "Public institutional HTML; corpus acquisition rights/permissions to confirm per Saradakosh policy",
            "acquisition_readiness": "READY FOR ACQUISITION",
            "outstanding_issues": "Not part of current Ma Sarada Life assignment; eligible for subsequent Bengali acquisition after TOC/volume boundary check."
        },
        {
            "book": "যুগনায়ক (Swami Gambhirananda — 3 Bengali Volumes)",
            "book_id": 59,
            "required_language": "Bengali",
            "required_volumes": "3",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/yuganayak/yuganayak_v1.html .. v3.html",
            "source_format": "Unicode HTML (3 files, ~127k words each; WITH AI-assistance disclaimer)",
            "completeness": "All 3 volumes HTTP 200",
            "authenticity": "Carries explicit AI-assisted transcription disclaimer; printed edition authoritative",
            "acquisition_permission_status": "External public reader link; AI-transcription reliability verification required",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Assess AI transcription reliability and page completeness across all 3 volumes before any acquisition."
        },
        {
            "book": "The Life of Swami Vivekananda by His Eastern and Western Disciples",
            "book_id": 49,
            "required_language": "English",
            "required_volumes": "2",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/life-of-swami-vivekananda-his-eastern-and-western-disciples/life-of-swami-vivekananda-his-eastern-and-western-disciples.html",
            "source_format": "Unicode HTML (465,856 words, combined Vols 1–2; no AI disclaimer)",
            "completeness": "Combined Vols 1–2 HTTP 200",
            "authenticity": "Advaita Ashrama edition hosted on RKMVERI",
            "acquisition_permission_status": "External public reader link; reuse verification pending",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Confirm both volumes' complete chapter parity and permission before acquiring."
        },
        {
            "book": "Reminiscences of Swami Vivekananda (1983 3rd Edition)",
            "book_id": 52,
            "required_language": "English",
            "required_volumes": "1",
            "available_digital_source": "https://www.ramakrishnavivekananda.info/reminiscences/reminiscences_of_sv.htm",
            "source_format": "Unicode HTML",
            "completeness": "Structurally verified 1983 edition",
            "authenticity": "1983 3rd edition",
            "acquisition_permission_status": "Unresolved authorization status (explicitly noted in policy & research-001-084)",
            "acquisition_readiness": "SOURCE REQUIRES VERIFICATION",
            "outstanding_issues": "Authorization/rights status remains unresolved."
        },
        {
            "book": "Swami Vivekananda in Contemporary Indian News, 1893–1902",
            "book_id": 55,
            "required_language": "English",
            "required_volumes": "4 (source covers Vols 1–3; Vol 4 gap)",
            "available_digital_source": "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/swami-vivekananda-in-contemporary-indian-news-1893-1902/swami-vivekananda-in-contemporary-indian-news-1893-1902.html",
            "source_format": "Unicode HTML (1,253,634 words, Vols 1–3)",
            "completeness": "Partial (Vols 1–3 present; Vol 4 explicitly missing)",
            "authenticity": "RKMVERI institutional host",
            "acquisition_permission_status": "External public reader link",
            "acquisition_readiness": "PARTIAL DIGITAL TEXT AVAILABLE",
            "outstanding_issues": "Volume 4 missing."
        },
        {
            "book": "Swami Vivekananda in the West: New Discoveries",
            "book_id": 50,
            "required_language": "English",
            "required_volumes": "6",
            "available_digital_source": "None public complete (Drive TMS ebooks has partial RTF/DOCX/EPUB files in 'TMS New Discoveries for Kindle', requiring separate audit)",
            "source_format": "No complete verified public source",
            "completeness": "All 6 volumes remain public gaps in library-v2 research",
            "authenticity": "Unverified",
            "acquisition_permission_status": "No public permission",
            "acquisition_readiness": "SOURCE UNAVAILABLE",
            "outstanding_issues": "No complete public digital 6-volume set; Drive TMS files require separate authorization & completeness inspection."
        },
    ]
    return register


def write_markdown_reports(sarada_audit: dict, register: list[dict]) -> None:
    lib_inv = json.loads((MANIFESTS_DIR / "library_v2_source_inventory.json").read_text(encoding="utf-8"))

    # 1. SOURCE_AVAILABILITY_REGISTER.md
    reg_lines = [
        "# Saradakosh — Book-Wise Source Availability Register",
        "",
        "Generated programmatically from `docs/library-v2/` and live source inspections under the **Online Text Acquisition Policy** (no OCR).",
        "",
        "## 1. Programmatic Summary of `docs/library-v2/` Inventory (`antigravity/v02-books-library`)",
        "",
        f"- **Baseline links preserved:** {lib_inv['baseline_links_count']}",
        f"- **Approved reader links:** {lib_inv['approved_reader_links_count']} (across {lib_inv['adj_counts'].get('approved_books')} books: `research-001-084.json`: {lib_inv['approved_by_ledger'].get('research-001-084.json', 0)}, `tms_ebooks_verified_drive_mirror_2026-11-01`: {lib_inv['approved_by_ledger'].get('tms_ebooks_verified_drive_mirror_2026-11-01', 0)})",
        f"- **Proposed additions:** {lib_inv['proposed_additions_count']}",
        f"- **Excluded new candidates:** {lib_inv['excluded_new_candidates_count']}",
        f"- **Baseline anomalies:** {lib_inv['baseline_anomalies_count']}",
        f"- **Required gaps:** {lib_inv['required_gaps_count']}",
        f"- **Unresolved books without public candidates (`research-001-168`):** {lib_inv['unresolved_books_without_candidates_count']}",
        "",
        "## 2. Foundational Corpus Source Availability Register",
        "",
        "| Book | Req. Lang | Vols | Available Digital Source | Source Format | Completeness | Authenticity | Permission Status | Readiness | Outstanding Issues |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in register:
        row = [
            r["book"],
            r["required_language"],
            r["required_volumes"],
            r["available_digital_source"].replace("|", "\\|"),
            r["source_format"].replace("|", "\\|"),
            r["completeness"].replace("|", "\\|"),
            r["authenticity"].replace("|", "\\|"),
            r["acquisition_permission_status"].replace("|", "\\|"),
            f"**{r['acquisition_readiness']}**",
            r["outstanding_issues"].replace("|", "\\|"),
        ]
        reg_lines.append("| " + " | ".join(row) + " |")
    (REPORTS_DIR / "SOURCE_AVAILABILITY_REGISTER.md").write_text("\n".join(reg_lines) + "\n", encoding="utf-8")

    # 2. REPORT_BY_ANTIGRAVITY.md
    rep = [
        "**REPORT BY ANTI-GRAVITY**",
        "",
        "## 1. Executive Decision — শ্রীমা সারদা দেবী (`Ma Sarada Life`)",
        "",
        "- **Book:** শ্রীমা সারদা দেবী (*Srima Sarada Devi*) by Swami Gambhirananda (Udbodhan Karyalaya)",
        "- **Required Language:** Bengali (single volume)",
        "- **Classification:** **`PARTIAL DIGITAL TEXT AVAILABLE`**",
        "- **Action Taken:** **Acquisition DEFERRED / SUSPENDED** in strict compliance with **Saradakosh — Online Text Acquisition Policy** (Sections 1, 6, and 8). No OCR was performed to acquire the corpus, no defective OCR text was staged into `G:\\My Drive\\Blog\\Sources\\Saradakosh\\Ma Sarada Life`, and the destination folder (`https://drive.google.com/drive/folders/1g5O8Yi8wKFrPxiOkF92aHU97KNU9kzW7`) remains clean (`0` `.md` files).",
        "",
        "## 2. Source Investigation & Completeness / Reliability Audit",
        "",
        "### A. RKMVU Digital Text (`https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html`)",
        f"- **HTTP Status & Size:** `200 OK`, `{sarada_audit['html_bytes']:,}` UTF-8 bytes, `{sarada_audit['total_page_containers']}` `.page-body-container` blocks, `{sarada_audit['total_body_words']:,}` words.",
        f"- **Edition:** 9th Edition (`নবম সংস্করণের নিবেদন`, Chaitra 1410 BS / 2004 CE; Udbodhan Karyalaya; modernized spelling/typesetting preserving prior pagination 1–424).",
        "- **Editorial Disclaimer (verbatim from page header):**",
        f"  > {sarada_audit['editorial_disclaimer']}",
        "- **What Is Present:**",
        "  - Frontmatter: `গ্রন্থকারের নিবেদন`, `প্রকাশকের নিবেদন` (8th ed., Phalgun 1393 BS), `নবম সংস্করণের নিবেদন`, and `সূচীপত্র`.",
        f"  - All `{sarada_audit['main_chapters_count']}` main chapters (`ch-1` `অবতরণিকা` through `ch-32` `লীলাসংবরণ`, printed pages `১`–`৩৯৬`), each ending at a complete sentence.",
        "  - `ap-1`: `পরিশিষ্ট — ঘটনা-পঞ্জিকা` (printed pages `৩৯৬`–`৪০০`).",
        "- **Blocking Completeness & Reliability Findings:**",
        "  1. **Mid-sentence truncation at printed page 401:** `ap-2` (`পরিশিষ্ট (পরিচয়-পত্রিকা)`) stops abruptly mid-sentence inside `(১) ভানুপিসি` (`...আর ভানুপিসি জড়সড় হইয়া যাইতেন; তখন ঠাকুর`). The following printed backmatter sections (pp. `৪০১`–`৪২৪`) are **completely missing**:",
        "     - Remainder of `(১) ভানুপিসি` (pp. 401–404)",
        "     - `(২) মৃগেন্দ্রের মা` (p. 405)",
        "     - `গ্রন্থের উপাদান` (p. 406)",
        "     - `শ্রীমায়ের জন্মকুণ্ডলী` (p. 407)",
        "     - `শ্রীমায়ের পিতৃকুলের বংশতালিকা` (p. 408)",
        "     - `নির্ঘণ্ট` / Index (pp. 409–424)",
        f"  2. **Body/Footnote scrambling on {len(sarada_audit['duplicate_or_scrambled_footnote_pages'])} pages:** Automated audit found body paragraphs and footnotes colliding, duplicating, or truncating on printed pages `45, 47, 77, 93, 180, 201, 303` (e.g. p. 45 `তাই পুত্রগণ ১ ‘লীলাপ্রসঙ্গ—`; p. 93 `যে বিষ ১ শ্রীযক্ষা দেবী থাকতেন। পরনে পারতেন।`; p. 303 scrambled sentences).",
        "  3. **Chronology table & frontmatter OCR errors:** `ঘটনা-পঞ্জিকা` contains `২৪ জ্যৈষ্ঠ, ১৮৭৯` (error for `১২৭৯`), `সিংহবাহিনী-মন্দিরে হত্যা` (`হত্যে`), `শাওড়ির গঙ্গাপ্রাপ্তি` (`শাশুড়ীর`), `ঘটনা ব্রিস্টাব বঙ্গাব্দ` (`খ্রিস্টাব্দ`), and shifted table cells; `fm-1` has `বাঞ্ছেনিপুণ্য` (`বাঙ্‌নৈপুণ্য`); `fm-3` has `চৈত্র ১৩০১` alongside `চৈত্র, ১৪১০`.",
        "",
        "### B. Other Inspected Sources (All Non-Usable Without Prohibited OCR or Purchase/Auth)",
        "- **Official Publisher (`https://udbodhan.org/`):** Commercial paid digital edition (`₹250`, requires sign-in; public sample restricted to 8 preview pages).",
        "- **Official Digital Platform (`https://publications.rkmm.org/bangla` -> `bengalibooks.rkmm.org`):** Hosts Swami Niramayananda's *Sri Sri Ma Sarada* (`শ্রীশ্রীমা সারদা`), not Swami Gambhirananda's *Srima Sarada Devi*.",
        "- **Internet Archive (`in.ernet.dli.2015.355765` [1955 2nd ed., 732p] & `in.ernet.dli.2015.456664` [1959/reprint ed., 430p]):** Scanned DLI PDFs with severely defective DjVu OCR (`বলা বাছলা ষে`, `গৃগীত`, `ভষ্ট`). Excluded under Policy Sections 1, 3, and 6.",
        "- **Google Drive (`01.SrimaSaradadevi.pdf`, `0B8uoysNu8mknU1NnaktGUFIxRVk` & `1JUOasKu_tj_6aiT4kB0i7xfoYQTJMfbO`):** 720-page (713 non-blank) image-only PDF of the 1955 2nd edition (`বৈশাখ, ১৩৬২`) with `0` embedded text characters (`Part-1..3.pdf` in `Holy Mother Sri Sarada Devi_Gambhirananda` is also image-only English `OmniPage 16` scan). Excluded under Policy Sections 1 & 6.",
        "- **Other Online Repositories (`ramakrishnavivekananda.info`, `vivekavani.com`, `rkmlibrary.com`, `rkmkashi.in`, `bn.wikisource.org`, `thakurmaaswamiji.com`):** Do not host Swami Gambhirananda's Bengali *Srima Sarada Devi*.",
        "",
        "## 3. Programmatic `docs/library-v2/` Source Inventory & Full Register",
        "",
        f"- Extracted `docs/library-v2/` inventory (`manifests/library_v2_source_inventory.json`): `{lib_inv['baseline_links_count']}` baseline links, `{lib_inv['approved_reader_links_count']}` approved reader links (`{lib_inv['adj_counts'].get('approved_books')}` books), `{lib_inv['proposed_additions_count']}` proposed additions, `{lib_inv['excluded_new_candidates_count']}` excluded candidates, `{lib_inv['unresolved_books_without_candidates_count']}` unresolved books without candidates.",
        "- Complete book-wise availability register written to `reports/SOURCE_AVAILABILITY_REGISTER.md` and `manifests/source_availability_register.json`.",
        "",
        "## 4. Destination & Repository Status",
        "",
        "- **Destination (`G:\\My Drive\\Blog\\Sources\\Saradakosh\\Ma Sarada Life`):** Clean (`0` `.md` files, `desktop.ini` only); no unverified/partial files written.",
        "- **Git Worktree:** Clean isolated branch `antigravity/ma-sarada-life` off `origin/main` (`a7f5ce5`). Temporary OCR benchmark files created prior to the Online Text Acquisition Policy were removed; binary source downloads are gitignored under `ma_sarada_work/sources/`.",
    ]
    (REPORTS_DIR / "REPORT_BY_ANTIGRAVITY.md").write_text("\n".join(rep) + "\n", encoding="utf-8")


def main() -> None:
    sarada_audit = audit_rkmvu_sarada()
    (REPORTS_DIR / "srima_sarada_devi_source_audit.json").write_text(
        json.dumps(sarada_audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    register = build_register(sarada_audit)
    (MANIFESTS_DIR / "source_availability_register.json").write_text(
        json.dumps(register, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_markdown_reports(sarada_audit, register)
    print("Generated manifests and reports successfully.")
    print("Sarada chapters:", sarada_audit["main_chapters_count"], "appendices:", sarada_audit["appendix_units_count"], "words:", sarada_audit["total_body_words"], "dup_fn:", len(sarada_audit["duplicate_or_scrambled_footnote_pages"]))


if __name__ == "__main__":
    main()
