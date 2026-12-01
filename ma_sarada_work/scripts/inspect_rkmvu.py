from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")

print("=== FRONTMATTER TEXT ===")
for fm_id in ["fm-1", "fm-2", "fm-3"]:
    el = soup.find(id=fm_id)
    if el:
        parent = el.parent
        print(f"--- {fm_id} (parent={parent.name} class={parent.get('class')}) ---")
        print(parent.get_text("\n", strip=True)[:2500])

print("\n=== ALL NAV / TOC LINKS ===")
for a in soup.select("a.toc-link"):
    print(a.get("href"), "|", a.get_text(" | ", strip=True))

print("\n=== IDS (non-page) ===")
for el in soup.find_all(id=True):
    eid = el["id"]
    if not eid.startswith("page-") and not eid.startswith("fn"):
        print(f"id={eid:15s} tag={el.name:5s} class={el.get('class')} text={el.get_text(' ', strip=True)[:80]}")

pages = soup.select(".page-body-container")
print("\nTotal .page-body-container:", len(pages))

fns = soup.select(".footnote")
print("Footnotes count:", len(fns))
for fn in fns[:10]:
    print("  FN:", fn.get_text(" ", strip=True)[:120])

imgs = soup.find_all("img")
print("Images count:", len(imgs))
for im in imgs[:20]:
    print("  IMG:", im.get("src"), "| alt:", im.get("alt"))
