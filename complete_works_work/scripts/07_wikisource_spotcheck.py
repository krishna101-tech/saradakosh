import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

WORK_DIR = Path(r"C:\Saradakosh antigravity\.worktrees\cw-corpus\complete_works_work")
STAGE_DIR = WORK_DIR / "stage_md"
OUT_PATH = WORK_DIR / "reports" / "wikisource_spotcheck.json"

UA = "SaradakoshCorpusAudit/1.0 (https://github.com/krishna101-tech/saradakosh)"

CHECKS = [
    {
        "filename": "01-02-003 Paper on Hinduism.md",
        "ws_query": "The Complete Works of Swami Vivekananda/Volume 1/Addresses at the Parliament of Religions/Paper on Hinduism",
        "phrases": [
            "Note from devotee",
            "three religions now stand in the world",
            "Vedas",
        ],
    },
    {
        "filename": "01-01-005 Introduction.md",
        "ws_query": "The Complete Works of Swami Vivekananda/Volume 1/Introduction",
        "phrases": [
            "eight volumes",
            "nine volumes",
            "Nivedita",
        ],
    },
    {
        "filename": "03-04-003 The Naturalness of Bhakti-Yoga and its Central Secret.md",
        "ws_query": "The Complete Works of Swami Vivekananda/Volume 3/Para-Bhakti or Supreme Devotion/The Naturalness of Bhakti-Yoga and its Central Secret",
        "phrases": [
            "naturalness",
            "central secret",
            "love",
        ],
    },
    {
        "filename": "09-05-007 One Circle More.md",
        "ws_query": "The Complete Works of Swami Vivekananda/Volume 9/Writings: Prose and Poems/One Circle More",
        "phrases": [
            "One Circle More",
            "circle",
            "handwritten",
        ],
    },
]


def api_get(params: dict) -> dict:
    url = "https://en.wikisource.org/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_and_fetch(query_title: str) -> tuple[str | None, str]:
    # Try exact parse first, then search if missing
    search = api_get({
        "action": "query",
        "list": "search",
        "srsearch": f'intitle:"{query_title.split("/")[-1]}" prefix:"The Complete Works of Swami Vivekananda/"',
        "srlimit": 5,
        "format": "json",
    })
    hits = search.get("query", {}).get("search", [])
    chosen = hits[0]["title"] if hits else query_title
    try:
        parsed = api_get({
            "action": "parse",
            "page": chosen,
            "prop": "text",
            "format": "json",
        })
        if "error" in parsed:
            return None, parsed["error"].get("info", "API error")
        html = parsed["parse"]["text"]["*"]
        text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
        text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return chosen, text
    except Exception as e:
        return None, str(e)


def main() -> None:
    results = []
    for item in CHECKS:
        md_path = STAGE_DIR / item["filename"]
        md_text = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
        md_norm = re.sub(r"\s+", " ", md_text).lower()

        resolved_title, wiki_text = resolve_and_fetch(item["ws_query"])
        wiki_norm = wiki_text.lower() if resolved_title else ""

        phrase_cmp = []
        for p in item["phrases"]:
            pl = p.lower()
            phrase_cmp.append(
                {
                    "phrase": p,
                    "in_our_md": pl in md_norm,
                    "in_wikisource": (pl in wiki_norm) if resolved_title else None,
                }
            )
        results.append(
            {
                "filename": item["filename"],
                "resolved_wikisource_title": resolved_title,
                "status": "ok" if resolved_title else wiki_text,
                "phrase_comparisons": phrase_cmp,
            }
        )
        print(f"{item['filename']} -> {resolved_title}: {phrase_cmp}")

    OUT_PATH.write_text(json.dumps({"checks": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
