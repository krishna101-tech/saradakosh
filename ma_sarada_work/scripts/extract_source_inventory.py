import json
from pathlib import Path
from collections import Counter

lib_dir = Path(r"C:\Saradakosh antigravity\docs\library-v2")
adj = json.loads((lib_dir / "adjudicated-public-links.json").read_text(encoding="utf-8"))
r1 = json.loads((lib_dir / "research-001-084.json").read_text(encoding="utf-8"))
r2 = json.loads((lib_dir / "research-085-168.json").read_text(encoding="utf-8"))

print("adjudicated keys:", list(adj.keys()) if isinstance(adj, dict) else type(adj))
if isinstance(adj, dict):
    for k, v in adj.items():
        if isinstance(v, list):
            print(f"  adj[{k!r}]: {len(v)} items")
            if v and isinstance(v[0], dict):
                print("    decisions:", Counter(x.get("decision") for x in v))

print("r1 type:", type(r1), list(r1.keys()) if isinstance(r1, dict) else len(r1))
print("r2 type:", type(r2), list(r2.keys()) if isinstance(r2, dict) else len(r2))

# Inspect target Sarada / Ramakrishna / Vivekananda books in r1 + revision-28
target_keywords = [
    "সারদা", "Sarada", "মায়ের কথা", "মায়ের পদপ্রান্তে", "মায়ের চিঠি",
    "মাতৃদর্শন", "মাতৃসান্নিধ্যে", "জয়রামবাটী", "বাণী ও রচনা", "যুগনায়ক",
    "পুঁথি", "Punthi", "New Discoveries", "Reminiscences", "Contemporary Indian News",
    "লীলাপ্রসঙ্গ", "কথামৃত", "Great Master", "Gospel of Sri Ramakrishna",
    "Life of Swami Vivekananda", "Complete Works"
]

def iter_books(obj):
    if isinstance(obj, dict):
        if "book_id" in obj and ("canonical_title" in obj or "title" in obj):
            yield obj
        for v in obj.values():
            yield from iter_books(v)
    elif isinstance(obj, list):
        for x in obj:
            yield from iter_books(x)

seen = {}
for b in list(iter_books(r1)) + list(iter_books(r2)):
    bid = b.get("book_id")
    t = str(b.get("canonical_title") or b.get("title") or "")
    ot = str(b.get("original_title") or "")
    if any(kw.lower() in (t + " " + ot).lower() for kw in target_keywords):
        seen[bid] = {
            "book_id": bid,
            "title": t,
            "original_title": ot,
            "author": b.get("author") or b.get("catalog_author"),
            "original_language": b.get("original_language") or b.get("catalog_original_language"),
            "research_status": b.get("research_status") or b.get("text_decision"),
            "outcome": b.get("outcome"),
            "candidates": [c.get("url") for c in b.get("candidates", []) if isinstance(c, dict)],
        }

print(f"\nMatched {len(seen)} target books in research-001-168:")
for bid in sorted(seen):
    item = seen[bid]
    print(f"  ID {bid:3d} | {item['title']} / {item['original_title']} | lang={item['original_language']} | status={item['research_status']} | outcome={item['outcome']}")
