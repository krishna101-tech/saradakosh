#!/usr/bin/env python3
"""Generate lightweight live HTML progress dashboard for Complete Works acquisition."""

import html
import json
from datetime import datetime, timezone
from pathlib import Path

WORK_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_PATH = WORK_ROOT / "cw_dashboard.html"


def write_dashboard(
    current_activity: str,
    manifest_entries: list[dict],
    failed_downloads: list[str] | None = None,
    unresolved_discrepancies: int = 0,
) -> None:
    failed_downloads = failed_downloads or []
    total_expected = len(manifest_entries)
    series_keys = {(e["volume"], e["series_number"]) for e in manifest_entries}
    downloaded = sum(1 for e in manifest_entries if e.get("retrieval_status") in ("downloaded", "cached", "epub_extracted"))
    converted = sum(1 for e in manifest_entries if e.get("conversion_status") == "converted")
    verified = sum(1 for e in manifest_entries if e.get("verification_status") == "verified")
    canon_verified = sum(1 for e in manifest_entries if e.get("canonical_verification_status") in ("matched", "verified_with_notes"))
    missing = sum(1 for e in manifest_entries if e.get("retrieval_status") in ("failed", "missing", "pending"))

    vol_stats = {}
    for v in range(1, 10):
        ve = [e for e in manifest_entries if e["volume"] == v]
        v_done = bool(ve) and all(e.get("verification_status") == "verified" for e in ve)
        vol_stats[v] = {
            "expected": len(ve),
            "downloaded": sum(1 for e in ve if e.get("retrieval_status") in ("downloaded", "cached", "epub_extracted")),
            "converted": sum(1 for e in ve if e.get("conversion_status") == "converted"),
            "verified": sum(1 for e in ve if e.get("verification_status") == "verified"),
            "canon_verified": sum(1 for e in ve if e.get("canonical_verification_status") in ("matched", "verified_with_notes")),
            "done": v_done,
        }

    vols_completed = sum(1 for s in vol_stats.values() if s["done"])
    if total_expected > 0:
        pct = round(
            100.0 * (0.25 * downloaded + 0.25 * converted + 0.25 * verified + 0.25 * canon_verified) / total_expected,
            1,
        )
    else:
        pct = 0.0

    rows_html = "\n".join(
        f"<tr><td>Vol {v}</td><td>{vol_stats[v]['expected']}</td><td>{vol_stats[v]['downloaded']}</td>"
        f"<td>{vol_stats[v]['converted']}</td><td>{vol_stats[v]['verified']}</td>"
        f"<td>{vol_stats[v]['canon_verified']}</td><td>{'DONE' if vol_stats[v]['done'] else 'IN PROGRESS'}</td></tr>"
        for v in range(1, 10)
    )

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="5">
<title>Saradakosh — Vivekananda Complete Works Progress</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 2rem; background: #faf8f4; color: #1f1b16; }}
  h1 {{ margin-bottom: .25rem; }}
  .meta {{ color: #666; margin-bottom: 1.5rem; }}
  .bar {{ background: #e5dfd5; height: 18px; border-radius: 9px; overflow: hidden; margin-bottom: 1.5rem; }}
  .fill {{ background: #9b4b1a; height: 100%; width: {pct}%; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }}
  .card {{ background: #fff; border: 1px solid #e2dbd0; border-radius: 8px; padding: .9rem 1rem; }}
  .card .lbl {{ font-size: .8rem; color: #6c645b; }}
  .card .val {{ font-size: 1.4rem; font-weight: 700; margin-top: .2rem; }}
  table {{ border-collapse: collapse; width: 100%; background: #fff; border: 1px solid #e2dbd0; }}
  th, td {{ padding: .55rem .75rem; border-bottom: 1px solid #eee8de; text-align: left; }}
  th {{ background: #f3ede3; }}
</style>
</head>
<body>
  <h1>The Complete Works of Swami Vivekananda — Acquisition Telemetry</h1>
  <div class="meta"><strong>Current activity:</strong> {html.escape(current_activity)} | <strong>Updated:</strong> {ts}</div>
  <div class="bar"><div class="fill"></div></div>
  <div class="grid">
    <div class="card"><div class="lbl">Overall Progress</div><div class="val">{pct}%</div></div>
    <div class="card"><div class="lbl">Volumes Completed</div><div class="val">{vols_completed} / 9</div></div>
    <div class="card"><div class="lbl">Total Series</div><div class="val">{len(series_keys)}</div></div>
    <div class="card"><div class="lbl">Expected Chapters</div><div class="val">{total_expected}</div></div>
    <div class="card"><div class="lbl">Downloaded / Extracted</div><div class="val">{downloaded}</div></div>
    <div class="card"><div class="lbl">Converted to MD</div><div class="val">{converted}</div></div>
    <div class="card"><div class="lbl">Conversion Verified</div><div class="val">{verified}</div></div>
    <div class="card"><div class="lbl">Canonically Verified</div><div class="val">{canon_verified}</div></div>
    <div class="card"><div class="lbl">Failed Downloads</div><div class="val">{len(failed_downloads)}</div></div>
    <div class="card"><div class="lbl">Missing Chapters</div><div class="val">{missing}</div></div>
    <div class="card"><div class="lbl">Unresolved Discrepancies</div><div class="val">{unresolved_discrepancies}</div></div>
  </div>
  <table>
    <thead><tr><th>Volume</th><th>Expected</th><th>Downloaded</th><th>Converted</th><th>Conv. Verified</th><th>Canon. Verified</th><th>Status</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
</body>
</html>
"""
    DASHBOARD_PATH.write_text(page, encoding="utf-8")
