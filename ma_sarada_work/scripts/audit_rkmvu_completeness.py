from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

print("=== CONTAINERS 0..3 ===")
for i in range(4):
    print(f"--- container[{i}] ---")
    print(pages[i].get_text("\n", strip=True))

print("\n=== CONTAINERS 400..405 (END OF FILE) ===")
for i in range(400, len(pages)):
    print(f"--- container[{i}] ---")
    print(pages[i].get_text("\n", strip=True))

print("\n=== CHECK ALL 406 CONTAINER HEADERS/PAGE NUMBERS ===")
page_nums = []
for i, pg in enumerate(pages):
    hdr = pg.select_one(".header")
    pn = pg.select_one(".page-number")
    htxt = hdr.get_text(" ", strip=True) if hdr else ""
    ptxt = pn.get_text(" ", strip=True) if pn else ""
    bn_digits = re.findall(r"[০-৯]+", htxt + " " + ptxt)
    page_nums.append((i, htxt, ptxt, bn_digits))

print("Containers with no header and no page-number:", [x[0] for x in page_nums if not x[1] and not x[2]])

# Check error indicators across full text
text = soup.get_text("\n")
latin_in_bn = re.findall(r"[\u0980-\u09FF]+[A-Za-z]+[\u0980-\u09FF]*|[A-Za-z]+[\u0980-\u09FF]+", text)
print("\nMixed Latin+Bengali tokens:", len(latin_in_bn), latin_in_bn[:30])
strange_chars = re.findall(r"[^\u0980-\u09FF\u0900-\u097FA-Za-z0-9\s.,;:!?()\[\]{}'\"‘’“”—–\-/।॥*+=\u200c\u200d•·↓↑✕☰❈]", text)
from collections import Counter
print("Strange chars:", Counter(strange_chars).most_common(30))
print("Has মৃগেন্দ্র:", "মৃগেন্দ্র" in text)
print("Has গ্রন্থের উপাদান:", "গ্রন্থের উপাদান" in text)
print("Has জন্মকুণ্ডলী:", "জন্মকুণ্ডলী" in text)
print("Has বংশতালিকা:", "বংশতালিকা" in text)
print("Has নির্ঘণ্ট:", "নির্ঘণ্ট" in text)
