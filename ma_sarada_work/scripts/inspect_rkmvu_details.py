from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")

print("=== FRONTMATTER FULL ===")
for fid in ["fm-1", "fm-2", "fm-3"]:
    el = soup.find(id=fid)
    if el:
        print(f"*** {fid} ***")
        print(el.parent.get_text("\n", strip=True))

print("\n=== TOC LINKS ===")
for a in soup.select("a.toc-link"):
    print(" ", a.get("href"), "->", a.get_text(" ", strip=True))

print("\n=== PAGE CONTAINERS CHECK ===")
pages = soup.select(".page-body-container")
print("Count:", len(pages))
# Check page numbers inside headers/page-number/etc
for idx, pg in enumerate(pages):
    hdr = pg.select_one(".header")
    pn = pg.select_one(".page-number")
    if idx < 10 or idx > len(pages) - 25:
        print(f"  container[{idx:3d}] id={pg.get('id')} hdr={hdr.get_text(' ', strip=True) if hdr else None} pn={pn.get_text(' ', strip=True) if pn else None} text={pg.get_text(' ', strip=True)[:70]}")
