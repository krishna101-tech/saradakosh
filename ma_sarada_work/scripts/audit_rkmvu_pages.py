from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

BN_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

def extract_pg_num(pg, idx):
    hdr = pg.select_one(".header")
    pn = pg.select_one(".page-number")
    txt = ""
    if pn:
        txt = pn.get_text(" ", strip=True)
    elif hdr:
        txt = hdr.get_text(" ", strip=True)
    nums = re.findall(r"[০-৯0-9]+", txt)
    if nums:
        return int(nums[0].translate(BN_TO_ASCII)), txt
    return None, txt

print("=== PAGE SEQUENCE AUDIT (containers 4..405) ===")
prev = 0
gaps = []
anomalies = []
for idx in range(4, len(pages)):
    pg = pages[idx]
    num, raw = extract_pg_num(pg, idx)
    expected = idx - 3  # container 4 -> page 1
    if num is not None and num != expected:
        anomalies.append((idx, expected, num, raw))
    # check if container is very short (< 150 chars)
    t = pg.get_text(" ", strip=True)
    if len(t) < 200:
        print(f"SHORT container[{idx}] (expected p.{expected}, got {num}): len={len(t)} text={t[:100]}")

print("Header/page-number mismatches vs expected sequential (container_idx - 3):")
for a in anomalies:
    print(" ", a)

print("\n=== CHAPTER-BY-CHAPTER STATS ===")
# Walk through elements in body order starting from pages[4]
chapters = []
cur = None
for idx in range(4, len(pages)):
    pg = pages[idx]
    # Check if a chapter/appendix heading starts in this page
    h2 = pg.find("h2", id=True)
    if h2:
        if cur:
            chapters.append(cur)
        cur = {
            "id": h2["id"],
            "title": h2.get_text(" ", strip=True),
            "start_idx": idx,
            "end_idx": idx,
            "pages": 0,
            "words": 0,
            "chars": 0,
            "footnotes": 0,
            "tables": 0,
        }
    if cur:
        cur["end_idx"] = idx
        cur["pages"] += 1
        txt = pg.get_text(" ", strip=True)
        cur["words"] += len(txt.split())
        cur["chars"] += len(txt)
        cur["footnotes"] += len(pg.select(".footnote"))
        cur["tables"] += len(pg.select(".table"))
if cur:
    chapters.append(cur)

for c in chapters:
    print(f"{c['id']:6s} | {c['title']:28s} | p.{c['start_idx']-3:3d}-{c['end_idx']-3:3d} ({c['pages']:2d}p) | words={c['words']:5d} | fn={c['footnotes']:2d} | tbl={c['tables']}")
print("Total units:", len(chapters), "Total words:", sum(c["words"] for c in chapters), "Total footnotes:", sum(c["footnotes"] for c in chapters))
