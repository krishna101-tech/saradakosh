from bs4 import BeautifulSoup
import pathlib
from collections import Counter

BASE = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources")

for fname in ["rkmvu_sarada.html", "rkmvu_mayer_katha.html"]:
    print("=========================================")
    print("FILE:", fname)
    soup = BeautifulSoup((BASE / fname).read_text(encoding="utf-8"), "html.parser")
    pages = soup.select(".page-body-container")
    child_sigs = Counter()
    for pg in pages:
        for ch in pg.children:
            if getattr(ch, "name", None):
                child_sigs[(ch.name, tuple(ch.get("class", [])))] += 1
    print("Direct children of .page-body-container:")
    for k, v in child_sigs.most_common():
        print(f"  {k}: {v}")

    # Inspect tables
    tables = soup.select(".table")
    print(f"Sample .table ({len(tables)} total):")
    for tbl in tables[:2]:
        print("  TBL:", tbl.get_text(" | ", strip=True)[:220])

    # Inspect centered-block
    cbs = soup.select(".centered-block")
    print(f"Sample .centered-block ({len(cbs)} total):")
    for cb in cbs[:5]:
        print("  CB:", repr(cb.get_text(" / ", strip=True)[:150]))
        if cb.find("p"):
            print("    child tags:", [c.name for c in cb.children if getattr(c, "name", None)])

    # Inspect inline tags inside p.paragraph
    inline_tags = Counter()
    for p in soup.select("p.paragraph"):
        for d in p.descendants:
            if getattr(d, "name", None):
                inline_tags[d.name] += 1
    print("Inline tags inside p.paragraph:", inline_tags)

# Also inspect container[166] and container[323..335] and c[209], c[297] in mayer_katha
mk = BeautifulSoup((BASE / "rkmvu_mayer_katha.html").read_text(encoding="utf-8"), "html.parser")
mk_pages = mk.select(".page-body-container")
print("\n=== MK c[166] (Part 2 prefaces) HTML ===")
print(mk_pages[166].prettify()[:2500])
print("\n=== MK c[209] & c[297] (dup footnotes) ===")
for idx in [209, 297]:
    print(f"--- c[{idx}] ---")
    print(mk_pages[idx].prettify()[-1500:])
