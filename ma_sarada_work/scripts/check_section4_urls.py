import json
import re
from pathlib import Path
import requests
from bs4 import BeautifulSoup

WORK_ROOT = Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work")
MANIFESTS_DIR = WORK_ROOT / "manifests"

def check_url_summary(url: str) -> dict:
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.encoding = r.apparent_encoding or "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        plain = soup.get_text(" ", strip=True)
        disc = ""
        for tag in soup.find_all(["h2", "h3", "div", "p"]):
            t = tag.get_text(" ", strip=True)
            if "Disclaimer" in t or "generated with the assistance of AI" in t or "AI-assisted" in t:
                disc = t[:300]
                break
        return {
            "url": url,
            "status": r.status_code,
            "bytes": len(r.content),
            "words": len(plain.split()),
            "title": soup.title.get_text(" ", strip=True) if soup.title else "",
            "disclaimer": disc,
        }
    except Exception as exc:
        return {"url": url, "error": str(exc)}

urls = [f"https://cs.rkmvu.ac.in/~tamal/vani_rachana/vol_{i:02d}.html" for i in range(1, 11)]
urls += [f"https://cs.rkmvu.ac.in/~tamal/yuganayak/yuganayak_v{i}.html" for i in range(1, 4)]
urls += [
    "https://www.ramakrishnavivekananda.info/banglabooks/srisriramakrishnapunthi/srkpunthi_contents.htm",
    "https://www.celextel.org/sri-sarada-devi/gospel-of-holy-mother-sarada-devi/",
    "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/holy-mother-sri-sarada-devi/holy-mother-sri-sarada-devi.html",
    "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/the-gospel-of-the-holy-mother/the-gospel-of-the-holy-mother.html",
    "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/life-of-swami-vivekananda-his-eastern-and-western-disciples/life-of-swami-vivekananda-his-eastern-and-western-disciples.html",
    "https://cs.rkmvu.ac.in/~tamal/EssentialBooks/swami-vivekananda-in-contemporary-indian-news-1893-1902/swami-vivekananda-in-contemporary-indian-news-1893-1902.html",
]

results = [check_url_summary(u) for u in urls]
(MANIFESTS_DIR / "section4_url_checks.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
for res in results:
    print(res.get("url").split("/")[-1], "->", res.get("status", res.get("error")), "| words:", res.get("words"), "| disc:", bool(res.get("disclaimer")), "|", res.get("disclaimer", "")[:90])
