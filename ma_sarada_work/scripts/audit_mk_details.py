from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_mayer_katha.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

print("=== CHECK BOUNDARY AROUND p.290 (c[308..314]) ===")
for i in range(308, 315):
    print(f"--- c[{i}] ---")
    print(pages[i].get_text("\n", strip=True)[:1000])

print("\n=== CHECK ALL '(N)' OR SIGNATURE LINES IN c[310..389] ===")
for i in range(310, len(pages)):
    for p in pages[i].find_all(["p", "h2", "h3"]):
        t = p.get_text(" ", strip=True)
        if re.match(r"^\([০-৯]+\)|^—", t) or "অন্যান্য" in t:
            print(f"c[{i}] {p.name}: {t[:120]}")

print("\n=== CHECK PART 2 INTRO c[165..169] & c[187..190] ===")
for i in [165, 166, 167, 187, 188, 189]:
    print(f"--- c[{i}] ---")
    print(pages[i].get_text("\n", strip=True)[:800])

print("\n=== CHECK FOOTNOTE COLLISIONS & DUPLICATE FOOTNOTES IN MAYER KATHA ===")
dup_fn = 0
for idx, pg in enumerate(pages):
    fns = pg.select(".footnote")
    if not fns:
        continue
    paras = [p for p in pg.select("p.paragraph") if not p.find_parent(class_="footnote")]
    last_p = paras[-1].get_text(" ", strip=True) if paras else ""
    for fn in fns:
        fnt = fn.get_text(" ", strip=True)
        if fnt[:18] in last_p:
            dup_fn += 1
            print(f"DUP FN c[{idx}]: para_tail={last_p[-80:]!r} | fn={fnt[:80]!r}")
print("Total dup footnotes:", dup_fn, "of", len(soup.select(".footnote")))

print("\n=== CHECK SHORT/EMPTY CONTAINERS ===")
for i, pg in enumerate(pages):
    t = pg.get_text(" ", strip=True)
    if len(t) < 200:
        print(f"SHORT c[{i}] len={len(t)}: {t!r}")
