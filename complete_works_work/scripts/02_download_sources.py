#!/usr/bin/env python3
"""Resumable, throttled, concurrent downloader for ramakrishnavivekananda.info HTML pages,
with automatic discovery of any hidden next/prev pages inside Volumes 1-9.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import write_dashboard

WORK_ROOT = Path(__file__).resolve().parents[1]
CACHE_HTML_DIR = WORK_ROOT / "cache" / "rv_html"
MANIFESTS_DIR = WORK_ROOT / "manifests"
INVENTORY_PATH = MANIFESTS_DIR / "cw_inventory.json"
DOWNLOAD_LOG_PATH = MANIFESTS_DIR / "rv_download_manifest.json"

RV_BASE = "https://www.ramakrishnavivekananda.info/vivekananda/"
HEADERS = {
    "User-Agent": "SaradakoshCorpusArchiver/1.0 (Academic/TextualPreservation)",
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
}

_thread_local = threading.local()


def get_session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        s = requests.Session()
        s.headers.update(HEADERS)
        adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=10)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        _thread_local.session = s
    return _thread_local.session


def is_valid_html(data: bytes) -> bool:
    if len(data) < 150:
        return False
    low = data[-4096:].lower()
    return b"</html>" in low or b"</body>" in low


def url_to_local(url: str) -> Path:
    assert url.startswith(RV_BASE), f"Unexpected URL outside RV_BASE: {url}"
    rel = url[len(RV_BASE):].split("#")[0]
    return CACHE_HTML_DIR / rel


def download_one(url: str, retries: int = 4) -> dict:
    out_path = url_to_local(url)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.exists():
        raw = out_path.read_bytes()
        if is_valid_html(raw):
            return {
                "url": url,
                "local_path": str(out_path.relative_to(WORK_ROOT)),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "status": "cached",
            }

    session = get_session()
    last_err = None
    for attempt in range(retries):
        try:
            time.sleep(0.04)  # polite throttling per worker
            resp = session.get(url, timeout=(15, 30))
            resp.raise_for_status()
            raw = resp.content
            if not is_valid_html(raw):
                raise RuntimeError(f"Truncated or invalid HTML ({len(raw)} bytes)")
            out_path.write_bytes(raw)
            return {
                "url": url,
                "local_path": str(out_path.relative_to(WORK_ROOT)),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "status": "downloaded",
            }
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * (2 ** attempt))

    return {
        "url": url,
        "local_path": str(out_path.relative_to(WORK_ROOT)),
        "bytes": 0,
        "sha256": "",
        "status": "failed",
        "error": str(last_err),
    }


def discover_nav_links(html_bytes: bytes, page_url: str) -> list[str]:
    text = html_bytes.decode("utf-8", errors="replace")
    soup = BeautifulSoup(text, "lxml")
    found = []
    for p in soup.find_all("p", class_="nav"):
        for a in p.find_all("a", href=True):
            target = urllib.parse.urljoin(page_url, a["href"]).split("#")[0]
            if target.startswith(RV_BASE + "volume_") and target.endswith(".htm"):
                if not target.endswith("contents.htm") and not target.endswith("addresses_at_the_parliament.htm"):
                    found.append(target)
    return found


def main() -> int:
    entries = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    urls_needed = sorted({u for e in entries for u in e.get("source_urls", [])})
    print(f"Unique RV URLs to acquire: {len(urls_needed)}", flush=True)

    results: dict[str, dict] = {}
    failed: list[str] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(download_one, u): u for u in urls_needed}
        done_cnt = 0
        for fut in as_completed(futures):
            res = fut.result()
            results[res["url"]] = res
            if res["status"] == "failed":
                failed.append(res["url"])
            done_cnt += 1
            if done_cnt % 150 == 0 or done_cnt == len(urls_needed):
                print(f"  Progress: {done_cnt}/{len(urls_needed)} (failed={len(failed)})", flush=True)
                # update partial status on dashboard
                for e in entries:
                    if e["source_type"] == "epub":
                        e["retrieval_status"] = "epub_extracted"
                    elif e["source_urls"]:
                        statuses = [results.get(u, {}).get("status", "pending") for u in e["source_urls"]]
                        if all(s in ("downloaded", "cached") for s in statuses):
                            e["retrieval_status"] = "downloaded"
                        elif any(s == "failed" for s in statuses):
                            e["retrieval_status"] = "failed"
                write_dashboard(f"Downloading RV HTML ({done_cnt}/{len(urls_needed)})", entries, failed)

    # Audit nav arrows across all downloaded pages for any hidden/unindexed volume_* pages
    known_set = set(urls_needed)
    hidden_discovered: set[str] = set()
    for u, res in results.items():
        if res["status"] in ("downloaded", "cached"):
            raw = (WORK_ROOT / res["local_path"]).read_bytes()
            for link in discover_nav_links(raw, u):
                if link not in known_set:
                    hidden_discovered.add(link)

    print(f"Nav-arrow audit: hidden unindexed volume_* links discovered = {len(hidden_discovered)}", flush=True)
    for h in sorted(hidden_discovered):
        print("  HIDDEN:", h, flush=True)

    # Update inventory
    for e in entries:
        if e["source_type"] == "epub":
            e["retrieval_status"] = "epub_extracted"
        else:
            statuses = [results[u]["status"] for u in e["source_urls"]]
            if all(s in ("downloaded", "cached") for s in statuses):
                e["retrieval_status"] = "downloaded"
            else:
                e["retrieval_status"] = "failed"

    INVENTORY_PATH.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    DOWNLOAD_LOG_PATH.write_text(
        json.dumps(
            {
                "total_urls": len(urls_needed),
                "failed_count": len(failed),
                "failed_urls": failed,
                "hidden_nav_links": sorted(hidden_discovered),
                "files": list(results.values()),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    write_dashboard("HTML download & nav-link audit complete", entries, failed)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
