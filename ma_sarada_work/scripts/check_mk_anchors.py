from bs4 import BeautifulSoup
import pathlib

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_mayer_katha.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")
anchors = ["fm-1", "fm-3", "fm-4"] + [f"sec-{i}" for i in range(1, 14)] + [f"p2-{i}" for i in range(1, 8)]
for aid in anchors:
    el = soup.find(id=aid)
    if not el:
        print("MISSING:", aid)
        continue
    par = el.parent
    pg = el.find_parent(class_="page-body-container")
    pg_idx = pages.index(pg)
    prev_p = par.find_previous_sibling(["p", "h2", "div"])
    ptxt = prev_p.get_text(" ", strip=True)[-45:] if prev_p else None
    print(f"{aid:7s} | pg={pg_idx:3d} | par={par.name}:{par.get('class')} | text={par.get_text(' ', strip=True)[:65]} | prev={ptxt}")
