from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_mayer_katha.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

print("=== ALL ELEMENTS WITH NON-PAGE IDS ===")
for el in soup.find_all(id=True):
    eid = el["id"]
    if not eid.startswith("page-") and not eid.startswith("p-") and not eid.startswith("fn"):
        print(f"  id={eid:15s} tag={el.name:4s} class={el.get('class')} | {el.get_text(' ', strip=True)[:100]}")

print("\n=== ALL .sec-anchor (TOC items) ===")
for el in soup.select(".sec-anchor"):
    print(" ", el.get("href") or el.get("id"), "|", el.get_text(" ", strip=True))

print("\n=== FRONTMATTER CONTAINERS (0..12) ===")
for i in range(min(12, len(pages))):
    print(f"--- container[{i}] ---")
    print(pages[i].get_text("\n", strip=True)[:800])

print("\n=== LAST 5 CONTAINERS ===")
for i in range(max(0, len(pages)-5), len(pages)):
    print(f"--- container[{i}] ---")
    print(pages[i].get_text("\n", strip=True)[:1000])

print("\n=== IMAGES & TABLES ===")
for im in soup.find_all("img"):
    print("IMG:", im.get("src"), "| alt:", im.get("alt"))
print("Tables count:", len(soup.select(".table")))
print("Footnotes count:", len(soup.select(".footnote")))
