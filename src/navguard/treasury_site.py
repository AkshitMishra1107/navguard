"""Render the separately labelled, real Treasury source and capture evidence."""

from __future__ import annotations

import html
import json
from decimal import Decimal
from pathlib import Path

from navguard.config import ROOT


def build_operations(report: dict, receipt: dict, output: Path, *, run_url: str = "") -> Path:
    if receipt.get("status") != "success" or receipt.get("stale") is not False:
        raise ValueError("Only a successful, fresh Treasury capture can be published")
    if report.get("schema_version") != 1 or not report.get("rates"):
        raise ValueError("Expected the versioned Treasury rates report")
    if run_url and not run_url.startswith("https://github.com/AkshitMishra1107/navguard/actions/runs/"):
        raise ValueError("Unexpected workflow run link")
    summary = report["summary"]
    raw_rows = len(report["rates"]) + summary.get("duplicate_count", 0)
    if summary["record_count"] != len(report["rates"]) or receipt["row_count"] != raw_rows:
        raise ValueError("Report, capture receipt and normalized row counts differ")
    if summary["latest_record_date"] != receipt["latest_record_date"]:
        raise ValueError("Report and receipt have different latest source dates")
    output.mkdir(parents=True, exist_ok=True)
    def escape(value):
        return html.escape(str(value), quote=True)
    rows = "".join(
        f'<tr><th scope="row">{escape(row["record_date"])}</th>'
        f'<td>{escape(row["annualized_effective_rate_percent"])}%</td>'
        f'<td>{escape(row["daily_factor"])}</td></tr>'
        for row in reversed(report["rates"])
    )
    values = [Decimal(row["annualized_effective_rate_percent"]) for row in report["rates"]]
    low, high = min(values), max(values)
    span = high - low or Decimal(1)
    points = " ".join(
        f"{30 + i * 840 / max(1, len(values) - 1):.2f},{170 - float((value - low) / span) * 130:.2f}"
        for i, value in enumerate(values)
    )
    hashes = "".join(
        f'<li><code>{escape(page["sha256"])}</code> ({escape(page["bytes"])} bytes)</li>'
        for page in receipt["raw_pages"]
    )
    run_link = f'<a href="{escape(run_url)}">Verified workflow run</a>' if run_url else '<span>Local verification run</span>'
    public_receipt = {
        key: receipt[key] for key in (
            "status", "fetched_at", "stale", "source_age_days", "pages", "row_count", "window", "latest_record_date"
        )
    }
    public_receipt["raw_pages"] = [{key: page[key] for key in ("sha256", "bytes")} for page in receipt["raw_pages"]]
    public_receipt.update(workflow_run_url=run_url, source="U.S. Treasury SLGS demand deposit rates",
                          capture_sla_hours=36, source_sla_days=7)
    (output / "receipt.json").write_text(json.dumps(public_receipt, indent=2) + "\n", encoding="utf-8")
    (output / "data.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>NAVGuard | Treasury daily operations</title><link rel="stylesheet" href="operations.css">
<script src="operations.js" defer></script></head>
<body data-fetched-at="{escape(receipt['fetched_at'])}" data-source-date="{escape(summary['latest_record_date'])}">
<a class="skip" href="#main">Skip to report</a>
<header><a href="../">NAVGuard</a><nav aria-label="Report navigation"><a href="../">NAV demo</a>
<a href="https://github.com/AkshitMishra1107/navguard">Source code</a>{run_link}</nav></header>
<main id="main"><div class="heading"><div><p class="source">U.S. Treasury · SLGS demand deposits</p>
<h1>Daily data, with evidence.</h1><p>This real Treasury rate feed is captured and validated automatically.
The mutual-fund catalog remains a separately labelled fictional demonstration.</p></div>
<div class="state"><strong id="capture-status">Capture verified</strong><span id="capture-age" aria-live="polite"></span>
<small>Daily schedule: 22:17 UTC / 03:47 IST. GitHub may delay scheduled jobs.</small></div></div>
<section class="summary" aria-label="Latest observation"><div><span>Annualized effective rate</span>
<strong>{escape(summary['latest_rate_percent'])}<small>%</small></strong><p>Source date: {escape(summary['latest_record_date'])}</p></div>
<dl><div><dt>Captured at (UTC)</dt><dd>{escape(receipt['fetched_at'])}</dd></div>
<div><dt>Daily observations checked</dt><dd>{escape(summary['record_count'])}</dd></div>
<div><dt>New / corrected / removed dates</dt><dd>{escape(summary['new_record_count'])} / {escape(summary['corrected_record_count'])} / {escape(summary['removed_record_count'])}</dd></div>
<div><dt>Daily factor</dt><dd>{escape(summary['latest_daily_factor'])}</dd></div></dl></section>
<section class="chart-section"><div><h2>Rate history</h2><p>{escape(report['window']['start_date'])} to {escape(report['window']['end_date'])}.
The first capture establishes a baseline; later runs compare the overlapping dates for corrections.</p></div>
<svg viewBox="0 0 900 215" role="img" aria-labelledby="chart-title chart-description">
<title id="chart-title">Annualized effective rate history, in percent</title>
<desc id="chart-description">{escape(len(values))} observations; minimum {escape(low)} percent and maximum {escape(high)} percent. Exact values are in the table below.</desc>
<path d="M30 185H870" stroke="#c4ceca" fill="none"/>
<polyline points="{points}" stroke="#16785c" stroke-width="3" fill="none"/>
<text x="30" y="208">{escape(report['rates'][0]['record_date'])}</text>
<text x="870" y="208" text-anchor="end">{escape(summary['latest_record_date'])}</text></svg></section>
<section class="checks"><h2>What this run verified</h2><ul>
<li><strong>Complete retrieval</strong><span>{escape(receipt['pages'])} API page(s), reconciled against the reported row count.</span></li>
<li><strong>Source contract</strong><span>Dates, finite decimal rates, daily factors, unique dates and requested date window.</span></li>
<li><strong>Freshness</strong><span>Latest source date is within seven calendar days. A separate daily monitor checks capture age against 36 hours.</span></li>
<li><strong>Reproducibility</strong><span>Original response bytes are archived with SHA-256 hashes in the workflow evidence artifact.</span></li>
</ul><p>Rate bounds are technical plausibility checks, not independent financial verification. This feed is interest-rate data;
it does not provide mutual-fund NAVs, returns or investment recommendations.</p></section>
<section><details><summary>Inspect all {escape(summary['record_count'])} observations</summary>
<div class="table-scroll" role="region" aria-label="Daily Treasury observations" tabindex="0"><table>
<caption>Treasury source observations, most recent first</caption><thead><tr><th scope="col">Source date</th>
<th scope="col">Annualized effective rate</th><th scope="col">Daily factor</th></tr></thead><tbody>{rows}</tbody></table></div></details></section>
<section class="provenance"><h2>Source and provenance</h2><p>
<a href="https://fiscaldata.treasury.gov/datasets/slgs-daily-rate-table/">Official Treasury dataset</a> ·
<a href="https://fiscaldata.treasury.gov/about-us/">Treasury reuse terms</a> ·
<a href="data.json" download>Download normalized data</a> · <a href="receipt.json">Capture receipt</a> ·
<a href="../docs/treasury-operations.html">Operating notes</a></p>
<details><summary>Raw API response checksums</summary><ul class="hashes">{hashes}</ul></details>
<p>Each successful daily run retains raw responses and validation artifacts for 30 days in GitHub Actions.
The dashboard is replaced only after validation succeeds. A failed run leaves the last verified page visible;
the age indicator and independent watchdog expose stale captures.</p></section></main>
<footer>Built by Akshit Mishra · Automatic source capture, validation and publication · {run_link}</footer></body></html>'''
    (output / "index.html").write_text(page, encoding="utf-8")
    for asset in ("operations.css", "operations.js"):
        (output / asset).write_text((ROOT / "site/assets" / asset).read_text(encoding="utf-8"), encoding="utf-8")
    catalog = output.parent / "index.html"
    if catalog.is_file():
        content = catalog.read_text(encoding="utf-8")
        if 'href="operations/index.html"' not in content:
            content = content.replace('</nav>', '<a href="operations/index.html">Treasury operations</a></nav>', 1)
            catalog.write_text(content, encoding="utf-8")
    return output / "index.html"
