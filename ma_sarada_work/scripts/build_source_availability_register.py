import json
import re
from pathlib import Path
from urllib.parse import quote
import requests
from bs4 import BeautifulSoup

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
LIB_DIR = Path(r"C:\Saradakosh antigravity\docs\library-v2")
CORPUS_DIR = Path(r"G:\My Drive\Blog\Sources\Saradakosh")
MANIFESTS_DIR = WORK_ROOT / "manifests"
REPORTS_DIR = WORK_ROOT / "reports"
MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def extract_library_v2_inventory() -> dict:
    adj = json.loads((LIB_DIR / "adjudicated-public-links.json").read_text(encoding="utf-8"))
    r1 = json.loads((LIB_DIR / "research-001-084.json").read_text(encoding="utf-8"))
    r2 = json.loads((LIB_DIR / "research-085-168.json").read_text(encoding="utf-8"))
    rev28 = {}
    for p in sorted((LIB_DIR / "revision-28").glob("research-*.json")):
        if p.name == "research-049-088-progress.json":
            continue
        rev28[p.name] = json.loads(p.read_text(encoding="utf-8"))

    baseline_links = adj.get("baseline_links", [])
    approved_reader_links = adj.get("approved_reader_links", [])
    proposed_additions = adj.get("proposed_additions", [])
    excluded_candidates = adj.get("excluded_new_candidates", [])
    baseline_anomalies = adj.get("baseline_anomalies", [])
    required_gaps = adj.get("required_gaps", [])

    # Categorize approved_reader_links by source_ledger
    by_ledger = {}
    for item in approved_reader_links:
        led = item.get("source_ledger", "unknown")
        by_ledger[led] = by_ledger.get(led, 0) + 1

    # Gather unresolved gaps from research-001-084 and research-085-168
    unresolved_gaps = []
    for b in r1.get("books", []):
        if not b.get("candidates"):
            unresolved_gaps.append({
                "book_id": b.get("book_id"),
                "title": b.get("canonical_title"),
                "original_title": b.get("original_title"),
                "language": b.get("original_language"),
                "status": b.get("research_status"),
                "outcome": b.get("outcome"),
            })
    for row in r2.get("rows", []):
        if not row.get("candidates"):
            unresolved_gaps.append({
                "book_id": row.get("book_id"),
                "title": row.get("canonical_title") or row.get("title"),
                "original_title": row.get("original_title"),
                "language": row.get("original_language"),
                "status": row.get("research_status") or row.get("status"),
                "outcome": row.get("outcome"),
            })

    summary = {
        "baseline_links_count": len(baseline_links),
        "approved_reader_links_count": len(approved_reader_links),
        "proposed_additions_count": len(proposed_additions),
        "excluded_new_candidates_count": len(excluded_candidates),
        "baseline_anomalies_count": len(baseline_anomalies),
        "required_gaps_count": len(required_gaps),
        "approved_by_ledger": by_ledger,
        "adj_counts": adj.get("counts", {}),
        "unresolved_books_without_candidates_count": len(unresolved_gaps),
        "unresolved_books_without_candidates": unresolved_gaps,
    }
    return summary


def probe_url(url: str) -> dict:
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.encoding = r.apparent_encoding or "utf-8"
        text = r.text
        soup = BeautifulSoup(text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        plain = soup.get_text(" ", strip=True)
        has_ai_disclaimer = "assisted" in plain.lower() or "assistance of ai" in plain.lower() or "ai-assisted" in plain.lower()
        return {
            "url": url,
            "http_status": r.status_code,
            "bytes": len(r.content),
            "title": title[:120],
            "plain_chars": len(plain),
            "plain_words": len(plain.split()),
            "has_ai_disclaimer": has_ai_disclaimer,
            "first_line": plain[:220],
        }
    except Exception as exc:
        return {"url": url, "error": str(exc)}


def main() -> None:
    inv = extract_library_v2_inventory()
    (MANIFESTS_DIR / "library_v2_source_inventory.json").write_text(
        json.dumps(inv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    urls_to_probe = [
        "https://cs.rkmvu.ac.in/~tamal/sarada/sarada.html",
        "https://cs.rkmvu.ac.in/~tamal/sarada/mayer_katha.html",
        "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/holy-mother-sri-sarada-devi/holy-mother-sri-sarada-devi.html",
        "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/the-gospel-of-the-holy-mother/the-gospel-of-the-holy-mother.html",
        "https://www.celextel.org/sri-sarada-devi/gospel-of-holy-mother-sarada-devi/",
        "https://www.ramakrishnavivekananda.info/banglabooks/srisriramakrishnapunthi/srkpunthi_contents.htm",
        "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/life-of-swami-vivekananda-his-eastern-and-western-disciples/life-of-swami-vivekananda-his-eastern-and-western-disciples.html",
        "https://cs.rkmvu.ac.in/~tamal/vani_rachana/vol_01.html",
        "https://cs.rkmvu.ac.in/~tamal/yuganayak/yuganayak_v1.html",
        "https://www.ramakrishnavivekananda.info/reminiscences/reminiscences_of_sv.htm",
        "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/swami-vivekananda-in-contemporary-indian-news-1893-1902/swami-vivekananda-in-contemporary-indian-news-1893-1902.html",
    ]
    probes = [probe_url(u) for u in urls_to_probe]
    (MANIFESTS_DIR / "online_source_probes.json").write_text(
        json.dumps(probes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    existing_corpus = {
        d.name: len(list(d.glob("*.md")))
        for d in sorted(CORPUS_DIR.iterdir())
        if d.is_dir()
    }
    print("=== LIBRARY V2 SUMMARY ===")
    print(json.dumps({k: v for k, v in inv.items() if k != "unresolved_books_without_candidates"}, indent=2, ensure_ascii=False))
    print("\n=== EXISTING DRIVE CORPUS FOLDERS ===")
    print(json.dumps(existing_corpus, indent=2, ensure_ascii=False))
    print("\n=== URL PROBES ===")
    for p in probes:
        print(p.get("url"), "->", p.get("http_status", p.get("error")), "| words:", p.get("plain_words"), "| AI_disc:", p.get("has_ai_disclaimer"), "| title:", p.get("title"))


if __name__ == "__main__":
    main()
