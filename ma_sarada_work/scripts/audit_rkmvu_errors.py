from bs4 import BeautifulSoup
import pathlib, re

html = pathlib.Path(r"C:\Saradakosh antigravity\.worktrees\ma-sarada-life\ma_sarada_work\sources\rkmvu_sarada.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")
pages = soup.select(".page-body-container")

# 1. Check all page transitions where previous page ends mid-sentence and check word continuity
# 2. Check for suspicious Bengali OCR patterns:
#    - stray quotes inside words or before words without closing quote
#    - Bengali digits inside Bengali words (e.g. ২য় is valid, others like ত৪র)
#    - impossible Unicode sequences: leading halant, double vowel signs, broken reph/ya-phala
#    - English/ASCII characters inside Bengali text
#    - Specific known OCR corruptions (ব্রিস্টাব, শাওড়ির, বাঞ্ছে, etc.)

full = soup.get_text("\n")
# Check double matras / invalid Bengali sequences
double_matra = re.findall(r"[\u09BE-\u09CC\u09D7]{2,}", full)
halant_start = re.findall(r"(?:^|\s)\u09CD\S*", full)
bn_with_digit = re.findall(r"[\u0980-\u09E5][০-৯]+[\u0980-\u09E5]+", full)
stray_single_quote = re.findall(r"\s‘[^\s‘’]+(?=\s)", full)

print("double_matra count:", len(double_matra), double_matra[:20])
print("halant_start count:", len(halant_start), halant_start[:20])
print("bn_with_digit count:", len(bn_with_digit), bn_with_digit[:20])
print("stray_single_quote (no closing ’ on same word):", len(stray_single_quote), stray_single_quote[:20])

# Check footnotes numbering per chapter
for i in range(4, len(pages)):
    pg = pages[i]
    fns = pg.select(".footnote")
    sups = pg.find_all("sup")
    if fns or sups:
        # check if footnote markers exist
        pass

# Check table cells in ap-1 (ঘটনা-পঞ্জিকা)
print("\n=== ঘটনা-পঞ্জিকা FULL TEXT ===")
for i in range(400, 405):
    print(f"--- p.{i-3} ---")
    print(pages[i].get_text(" | ", strip=True))
