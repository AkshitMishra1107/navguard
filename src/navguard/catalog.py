"""Build a database-free catalog, excluding all live NAV series and evidence values."""

from __future__ import annotations

import html
import json
import re
import shutil
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from navguard.analytics import direct_regular_gap, leaderboard
from navguard.config import NOTICE, ROOT, contract, load_yaml, rules, thresholds
from navguard.evidence import ledger
from navguard.warehouse import Warehouse

PUBLIC_DOCS = {
    'PROGRESS.md', 'architecture.md', 'brd.md', 'data-dictionary.md',
    'demo-script.md', 'eval-report.md', 'evidence-ledger.md', 'insight-memo.md',
    'local-assistant-routing.md', 'nav-audit-trail.md', 'project-overview.md',
    'rule-coverage.md', 'runbook.md', 'source-to-target.md', 'test-plan.md',
    'ci-cd.md', 'resume.md', 'milestones.md', 'treasury-operations.md',
    'incidents/drill-01.md', 'incidents/drill-02.md', 'incidents/drill-03.md',
    'decisions/0001-platform.md', 'decisions/0002-trust.md', 'decisions/0003-publication.md',
}
SITE_MARKER = '.navguard-generated'


def replace_directory(source: Path, target: Path) -> None:
    """Retry only transient Windows sharing locks, without changing permissions."""
    for attempt in range(5):
        try:
            source.rename(target)
            return
        except PermissionError as error:
            if getattr(error, 'winerror', None) not in {5, 32, 33} or attempt == 4:
                raise
            time.sleep(0.1 * 2**attempt)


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
    """Replace an owned generated site; never merge private/stale build assets."""
    if output.is_symlink():
        raise ValueError('Refusing a symlink as generated output')
    output = output.resolve()
    if db.path.is_relative_to(output) or ROOT == output or ROOT.is_relative_to(output):
        raise ValueError('Generated output must not contain the warehouse or source project')
    if output.exists() and any(output.iterdir()) and not (output / SITE_MARKER).is_file():
        # Recognize sites made by the earlier generator without accepting arbitrary directories.
        index, scorecard = output / 'index.html', output / 'scorecard.json'
        legacy = (index.is_file() and scorecard.is_file()
                  and 'id="navguard-data"' in index.read_text(encoding='utf-8'))
        if not legacy:
            raise ValueError('Output is not an owned NAVGuard generated directory; choose an empty path')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.navguard-site-', dir=output.parent) as folder:
        staging = Path(folder) / 'site'
        _write_site(db, staging)
        (staging / SITE_MARKER).write_text('NAVGuard generated site v1\n', encoding='utf-8')
        # A rollback failure must never let TemporaryDirectory delete the last good site.
        previous = output.parent / f'.{output.name}.backup-{uuid.uuid4().hex}'
        if output.exists():
            replace_directory(output, previous)
        try:
            replace_directory(staging, output)
        except OSError:
            if previous.exists():
                try:
                    replace_directory(previous, output)
                except OSError as rollback_error:
                    raise RuntimeError(f'Previous generated site preserved at {previous}') from rollback_error
            raise
        if previous.exists():
            shutil.rmtree(previous)
    return output / 'index.html'


def _write_site(db: Warehouse, output: Path) -> None:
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
        if source.relative_to(ROOT / 'docs').as_posix() not in PUBLIC_DOCS:
            continue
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
    # dbt manifests can belong to a different private database. They are separate
    # verification artifacts, never copied from an unrelated previous build.
