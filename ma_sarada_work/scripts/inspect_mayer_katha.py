from bs4 import BeautifulSoup
import pathlib, re
from collections import Counter

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_mayer_katha.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")

print("=== CLASSES ===")
classes = Counter()
for el in soup.find_all(True):
    for c in el.get("class", []):
        classes[c] += 1
print(classes.most_common(40))

print("\n=== TOC LINKS ===")
for a in soup.select("a.toc-link"):
    print(a.get("href"), "|", a.get_text(" | ", strip=True))

print("\n=== ALL H1/H2/H3 WITH IDS OR CHAPTERS ===")
for h in soup.find_all(["h1", "h2", "h3"]):
    print(f"{h.name} id={h.get('id')} class={h.get('class')} | {h.get_text(' ', strip=True)[:100]}")

pages = soup.select(".page-body-container")
print("\nTotal .page-body-container:", len(pages))
for i in [0, 1, 2, 3, 4, 5, len(pages)-3, len(pages)-2, len(pages)-1]:
    if 0 <= i < len(pages):
        print(f"--- container[{i}] ---")
        print(pages[i].get_text("\n", strip=True)[:600])
