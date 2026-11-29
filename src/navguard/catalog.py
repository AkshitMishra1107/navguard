"""Build a database-free catalog, excluding all live NAV series and evidence values."""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from navguard.analytics import direct_regular_gap, leaderboard
from navguard.config import NOTICE, ROOT, contract, load_yaml, rules, thresholds
from navguard.evidence import ledger
from navguard.warehouse import Warehouse


def build_bundle(db: Warehouse) -> dict:
    runs = db.rows("""select run_id,fetched_at,status,source_kind,rows_loaded,rows_rejected,
        nonblank_lines,heading_lines,header_lines,unchanged,published from pipeline_runs order by fetched_at""")
    latest = runs[-1] if runs else None
    latest_id = latest["run_id"] if latest else ""
    synthetic = bool(runs) and all(r["source_kind"] == "synthetic" for r in runs)
    trend = db.rows("""select p.fetched_at,avg(s.trust_score) as score,avg(s.rule_coverage) as coverage
        from pipeline_runs p left join scheme_trust s on p.run_id=s.run_id
        group by p.run_id,p.fetched_at order by p.fetched_at""")
    dimensions = db.rows(
        """select dimension,status,count(*) as count from dq_results
        where run_id=? group by dimension,status order by dimension""",
        [latest_id],
    )
    incidents = db.rows("""select incident_key,rule_id,scope,severity,dimension,status,first_seen,last_seen,
        resolved_at,occurrences,root_cause,issue_url from dq_incidents order by first_seen desc""")
    counts = db.rows(
        """select category,fund_house,count(*) as rows from observations
        where run_id=? group by category,fund_house order by category,fund_house""",
        [latest_id],
    )
    scores = db.rows("select * from scheme_trust where run_id=?", [latest_id])
    metrics = (
        db.rows("select * from analytics_metrics order by scheme_code,horizon_days") if synthetic else []
    )
    histories = (
        db.rows("""select o.scheme_code,o.nav_date,o.nav,s.trust_score from observations o
        join pipeline_runs p on o.run_id=p.run_id left join scheme_trust s
        on o.run_id=s.run_id and o.scheme_code=s.scheme_code
        where o.typed_valid=1 and p.published=1 order by o.nav_date""")
        if synthetic
        else []
    )
    reconciliation = db.rows("select * from reconciliation_results where run_id=?", [latest_id])
    if not synthetic:
        for row in reconciliation:
            row["detail"] = "Detailed reference values remain in the private warehouse."
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "synthetic" if synthetic else "live" if runs else "empty",
        "backend": db.backend,
        "notice": NOTICE,
        "latest": latest,
        "runs": runs,
        "trend": trend,
        "dimensions": dimensions,
        "incidents": incidents,
        "source_counts": counts,
        "scores": scores,
        "metrics": metrics,
        "history": histories,
        "leaderboard": leaderboard(db) if synthetic else [],
        "plan_gaps": direct_regular_gap(db) if synthetic else [],
        "reconciliation": reconciliation,
        "rules": rules(),
        "thresholds": thresholds(),
        "contract": contract(),
        "glossary": load_yaml("contracts/glossary.yml")["terms"],
        "evidence": ledger(db),
        "publication_note": "Fictional schemes and NAVs for demonstration only"
        if synthetic
        else "Live NAV series and evidence values are excluded. Review permission before publishing derived aggregates.",
    }


def build_site(db: Warehouse, output: Path) -> Path:
    from markdown_it import MarkdownIt

    output.mkdir(parents=True, exist_ok=True)
    bundle = build_bundle(db)
    # Escape '<' so source-provided text can never terminate the JSON script element.
    encoded = json.dumps(bundle, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    template = (ROOT / "site/templates/index.html").read_text(encoding="utf-8")
    (output / "index.html").write_text(template.replace("__NAVGUARD_DATA__", encoded), encoding="utf-8")
    (output / "scorecard.json").write_text(encoded, encoding="utf-8")
    shutil.copytree(ROOT / "site/assets", output / "assets", dirs_exist_ok=True)
    docs = output / "docs"
    docs.mkdir(exist_ok=True)
    renderer = MarkdownIt("commonmark", {"html": False}).enable("table")
    for source in (ROOT / "docs").rglob("*.md"):
        relative = source.relative_to(ROOT / "docs").with_suffix(".html")
        target = docs / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        prefix = "../" * (len(relative.parts))
        markdown = re.sub(r"(\]\([^\s)]+)\.md(\))", r"\1.html\2", source.read_text(encoding="utf-8"))
        content = renderer.render(markdown)
        page = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(source.stem)} - NAVGuard</title><link rel="stylesheet" href="{prefix}assets/app.css"><body><main class="document"><a href="{prefix}index.html#catalog">Back to catalog</a>{content}<footer>{NOTICE}</footer></main></body></html>'
        target.write_text(page, encoding="utf-8")
    if bundle["mode"] == "synthetic":
        (output / "assistant/eval").mkdir(parents=True, exist_ok=True)
        published = ROOT / "assistant/eval/published"
        if published.exists():
            shutil.copytree(published, output / "assistant/eval/published", dirs_exist_ok=True)
        shutil.copy2(ROOT / "assistant/eval/gold.jsonl", output / "assistant/eval/gold.jsonl")
    manifest = ROOT / "dbt/target/manifest.json"
    # dbt docs may contain compiled source values; copy only on the synthetic path.
    if bundle["mode"] == "synthetic" and manifest.exists():
        target = output / "dbt"
        target.mkdir(exist_ok=True)
        for name in ("index.html", "manifest.json", "catalog.json"):
            source = ROOT / "dbt/target" / name
            if source.exists():
                shutil.copy2(source, target / name)
    return output.resolve() / "index.html"
