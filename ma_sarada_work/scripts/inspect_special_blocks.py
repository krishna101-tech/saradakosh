from bs4 import BeautifulSoup
import pathlib

BASE = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources")

for fname in ["rkmvu_sarada.html", "rkmvu_mayer_katha.html"]:
    print("=========================================")
    print("FILE:", fname)
    soup = BeautifulSoup((BASE / fname).read_text(encoding="utf-8"), "html.parser")
    pages = soup.select(".page-body-container")

    # 1. Check any centered-block that does NOT strictly contain .header or .page-number
    non_hdr_cb = []
    for i, cb in enumerate(soup.select(".centered-block")):
        children = [c for c in cb.children if getattr(c, "name", None)]
        classes = [tuple(c.get("class", [])) for c in children]
        if not all(cl in [("header",), ("page-number",)] for cl in classes):
            non_hdr_cb.append((i, classes, cb.get_text(" | ", strip=True)[:150]))
    print("Non-header centered-blocks:", len(non_hdr_cb), non_hdr_cb[:15])

    # 2. Check all sidebar, figure, figcaption, multi-column-row
    for sel in ["aside.sidebar", "figure.image", "figcaption.image-caption", "div.multi-column-row", "div.table"]:
        els = soup.select(sel)
        print(f"{sel} ({len(els)}):")
        for idx, el in enumerate(els):
            pg = el.find_parent(class_="page-body-container")
            pg_idx = pages.index(pg) if pg in pages else -1
            print(f"  [{idx}] pg={pg_idx}: {el.get_text(' | ', strip=True)[:180]}")
