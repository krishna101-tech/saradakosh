from bs4 import BeautifulSoup
import pathlib

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

print("=== INSPECTING SPECIFIC SHORT CONTAINERS ===")
for idx in [15, 16, 17, 163, 164, 201, 202, 261, 262, 346, 347, 405]:
    print(f"--- container[{idx}] (len={len(pages[idx].get_text(' ', strip=True))}) ---")
    print(pages[idx].get_text("\n", strip=True))

print("\n=== CHECKING ALL 32 CHAPTERS LAST 120 CHARS ===")
cur_id = None
cur_pages = []
chapters = []
for idx in range(4, len(pages)):
    h2 = pages[idx].find("h2", id=True)
    if h2:
        if cur_id:
            chapters.append((cur_id, cur_pages))
        cur_id = h2["id"] + " " + h2.get_text(" ", strip=True)
        cur_pages = [pages[idx]]
    elif cur_id:
        cur_pages.append(pages[idx])
if cur_id:
    chapters.append((cur_id, cur_pages))

for cid, plist in chapters:
    last_txt = plist[-1].get_text(" ", strip=True)
    # also check if any page inside plist ends without punctuation? No, paragraphs cross pages.
    # Check chapter END punctuation!
    print(f"{cid:32s} | pages={len(plist):2d} | ends: {last_txt[-90:]!r}")
