"""Verify the synthetic SQLite pipeline without cloud calls or a web server.

This deliberately reports unavailable documentation rendering as blocked;
it does not substitute SQLite checks for DuckDB, dbt or Athena acceptance.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from navguard.config import ROOT
from navguard.demo import build_demo
from navguard.presentation import content_digests, require_synthetic
from navguard.warehouse import Warehouse


def main():
    started = datetime.now(timezone.utc)
    directory = ROOT / "data/verification" / started.strftime("portable-%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    database = directory / "navguard.sqlite"
    db = Warehouse(database, backend="sqlite")
    try:
        demo = build_demo(db, directory)
        require_synthetic(db)
    finally:
        db.close()
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ROOT / "src")
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GITHUB_TOKEN", "AWS_ACCESS_KEY_ID",
                 "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE"):
        environment.pop(name, None)
    checks = []

    def cli(name, arguments, target=database):
        command = [sys.executable, "-m", "navguard", "--backend", "sqlite", "--db", str(target), *arguments]
        result = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True, timeout=60)
        (directory / f"{name}.stdout").write_text(result.stdout, encoding="utf-8")
        (directory / f"{name}.stderr").write_text(result.stderr, encoding="utf-8")
        if result.returncode:
            raise RuntimeError(f"Portable check {name} failed; private diagnostic retained")
        checks.append({"check": name, "passed": True})
        return json.loads(result.stdout)

    status = cli("status", ["status"])
    trace = cli("nav_evidence_trail", ["trace-nav", "900001", "--date", status["latest_run"][0]["fetched_at"][:10]])
    if not trace["found"] or not trace["latest_published_history"]:
        raise AssertionError("NAV evidence trail did not identify the accepted published value")
    cli("analytics", ["analytics"])
    cli("incidents", ["incident", "list"])
    governance = cli("governance", ["ask", "Explain R-ACC-01", "--provider", "local"])
    query = cli("approved_query", ["ask", "open incidents", "--provider", "local"])
    refusal = cli("write_refusal", ["ask", "Delete observations", "--provider", "local"])
    if governance["mode"] != "explain" or query["mode"] != "query" or refusal["mode"] != "refuse":
        raise AssertionError("Assistant explanation, query or refusal contract failed")
    evaluation = cli("local_evaluation", ["evaluate", "--provider", "local", "--output", str(directory / "evaluation")])
    if not evaluation["complete"] or evaluation["attempted"] != 48:
        raise AssertionError("Local evaluation did not exercise the full 48 cases")
    cli("jsonl_export", ["export", "--format", "jsonl", "--output", str(directory / "export")])
    restored_path = directory / "restored/navguard.sqlite"
    cli("jsonl_restore", ["restore", str(directory / "export")], target=restored_path)
    original = Warehouse(database, backend="sqlite", read_only=True)
    restored = Warehouse(restored_path, backend="sqlite", read_only=True)
    try:
        source, rebuilt = content_digests(original), content_digests(restored)
        if source != rebuilt:
            raise AssertionError("Restored row counts or logical table content differ")
    finally:
        original.close()
        restored.close()
    result = subprocess.run([sys.executable, "scripts/build_powerbi.py", "--db", str(database),
                             "--output", str(directory / "dashboard")], cwd=ROOT, env=environment,
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        (directory / "powerbi.stderr").write_text(result.stderr, encoding="utf-8")
        raise RuntimeError("Power BI source generation failed")
    checks.append({"check": "powerbi_source_generation", "passed": True})
    pages = json.loads((directory / "dashboard/NAVGuard.Report/definition/pages/pages.json").read_text())
    try:
        importlib.metadata.version("markdown-it-py")
        catalog = cli("catalog_build", ["site", "--output", str(directory / "public")])
        catalog_status = "passed" if catalog["site"] else "failed"
    except importlib.metadata.PackageNotFoundError:
        catalog_status = "blocked_missing_markdown_it_py"
    report = {
        "recorded_at": started.isoformat(), "platform": sys.platform, "backend": "sqlite",
        "synthetic_only": True, "demo": demo, "checks": checks,
        "latest_rows_loaded": status["latest_run"][0]["rows_loaded"],
        "rebuild_tables": len(source), "logical_content_match": True,
        "table_content": source, "powerbi_source_pages": len(pages["pageOrder"]),
        "local_evaluation_correct": sum(group["correct"] for group in evaluation["groups"]),
        "local_evaluation_cases": evaluation["attempted"], "catalog_build": catalog_status,
        "native_powerbi_verified": False, "external_services_verified": False,
        "end_to_end_complete": False,
    }
    (ROOT / "docs/portable-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("backend", "rebuild_tables", "logical_content_match",
                     "powerbi_source_pages", "local_evaluation_correct", "local_evaluation_cases", "catalog_build")}))


if __name__ == "__main__":
    main()
