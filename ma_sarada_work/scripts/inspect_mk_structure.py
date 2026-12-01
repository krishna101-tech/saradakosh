from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_mayer_katha.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

print("=== ALL .sec-anchor WITH PARENTS/TEXT ===")
for el in soup.select(".sec-anchor"):
    par = el.parent
    pg = el.find_parent(class_="page-body-container")
    pg_idx = pages.index(pg) if pg in pages else -1
    hdr = pg.select_one(".header").get_text(" ", strip=True) if pg and pg.select_one(".header") else ""
    print(f"id={str(el.get('id')):8s} | pg_idx={pg_idx:3d} | hdr={hdr:25s} | par={par.name}:{par.get('class')} | text={par.get_text(' ', strip=True)[:90]}")

print("\n=== TOC / INDEX CONTAINERS ===")
for i in range(0, 12):
    t = pages[i].get_text(" ", strip=True)
    if "সূচী" in t or "পৃষ্ঠা" in t or "দ্বিতীয়" in t:
        print(f"--- container[{i}] ---")
        print(pages[i].get_text("\n", strip=True))

print("\n=== CHECK ALL HEADERS/PAGE NUMBERS IN SECOND HALF (containers 240..389) ===")
for i in range(240, len(pages)):
    pg = pages[i]
    hdr = pg.select_one(".header").get_text(" ", strip=True) if pg.select_one(".header") else ""
    pn = pg.select_one(".page-number").get_text(" ", strip=True) if pg.select_one(".page-number") else ""
    hls = [h.get_text(" ", strip=True) for h in pg.select("h2.headline, h2.section-title")]
    if hls or not hdr:
        print(f"c[{i:3d}] hdr={hdr:25s} pn={pn:6s} h2={hls[:3]} | {pg.get_text(' ', strip=True)[:80]}")
