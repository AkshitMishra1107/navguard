"""Record actual local commands and a synthetic JSONL rebuild for presentation."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from navguard.catalog import build_bundle
from navguard.config import ROOT
from navguard.presentation import content_digests, require_synthetic
from navguard.warehouse import Warehouse


def normalize_paths(value):
    if isinstance(value, str):
        return value.replace(str(ROOT), "[workspace]").replace(ROOT.as_posix(), "[workspace]")
    if isinstance(value, list):
        return [normalize_paths(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_paths(item) for key, item in value.items()}
    return value


def main():
    database = ROOT / "data/demo/navguard.sqlite"
    db = Warehouse(database, backend="sqlite", read_only=True)
    try:
        require_synthetic(db)
    finally:
        db.close()
    started = datetime.now(timezone.utc)
    work = ROOT / "data/portfolio" / started.strftime("%Y%m%dT%H%M%S%fZ")
    work.mkdir(parents=True)
    output = ROOT / "docs/media/demo-evidence.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    evidence = {
        "recorded_at": started.isoformat(), "data_provenance": "synthetic", "backend": "sqlite",
        "method": "Actual CLI JSON responses; workspace paths normalized; no screen recording or native Power BI execution is implied.",
        "commands": [], "complete": False,
    }
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ROOT / "src")
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GITHUB_TOKEN", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        environment.pop(name, None)

    def record(label, arguments, target=database):
        command = [sys.executable, "-m", "navguard", "--backend", "sqlite", "--db", str(target), *arguments]
        result = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=60)
        if result.returncode:
            (work / (label + "-error.log")).write_text(result.stderr, encoding="utf-8")
            raise RuntimeError(f"Local demonstration command {label} failed; private diagnostic retained")
        evidence["commands"].append({
            "id": label,
            "command": subprocess.list2cmdline(["python", "-m", "navguard", "--backend", "sqlite", "--db", str(target), *arguments]),
            "argv": normalize_paths(["python", "-m", "navguard", "--backend", "sqlite", "--db", str(target), *arguments]),
            "result": normalize_paths(json.loads(result.stdout)),
            "stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
            "exit_code": result.returncode,
        })
        output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {label}", flush=True)

    record("status", ["status"])
    record("analytics", ["analytics"])
    record("incidents", ["incident", "list"])
    record("governance", ["ask", "Explain R-ACC-01", "--provider", "local"])
    record("query", ["ask", "open incidents", "--provider", "local"])
    record("refusal", ["ask", "Delete observations", "--provider", "local"])
    record("evaluation", ["evaluate", "--provider", "local", "--output", str(work / "evaluation")])
    record("export", ["export", "--format", "jsonl", "--output", str(work / "export")])
    restored_path = work / "restored/navguard.sqlite"
    record("restore", ["restore", str(work / "export")], target=restored_path)
    db = Warehouse(database, backend="sqlite", read_only=True)
    restored = Warehouse(restored_path, backend="sqlite", read_only=True)
    try:
        require_synthetic(db)
        original = content_digests(db)
        rebuilt = content_digests(restored)
        bundle = build_bundle(db)
        evidence["dataset"] = {
            name: bundle[name] for name in ("latest", "runs", "trend", "dimensions", "scores", "metrics", "history", "plan_gaps", "reconciliation")
        }
        evidence["dataset"]["incidents"] = [
            {key: row[key] for key in ("rule_id", "scope", "severity", "status", "first_seen", "occurrences")}
            for row in bundle["incidents"]
        ]
        evidence["rule_count"] = len(bundle["rules"])
        evidence["restore_checks"] = [
            {"table": name, "rows": record["rows"], "sha256": record["sha256"], "match": record == rebuilt[name]}
            for name, record in original.items()
        ]
    finally:
        db.close()
        restored.close()
    if not all(check["match"] for check in evidence["restore_checks"]):
        raise ValueError("Demonstration export/rebuild content mismatch")
    for key, filename in (("deployment", "deployment-receipt.json"), ("aws_checks", "aws-verification.json"), ("local_tests", "validation.json")):
        evidence[key] = json.loads((ROOT / "docs" / filename).read_text(encoding="utf-8"))
    evidence["complete"] = True
    output.write_text(json.dumps(normalize_paths(evidence), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"commands": len(evidence["commands"]), "tables_rebuilt": len(evidence["restore_checks"]), "content_match": True}))


if __name__ == "__main__":
    main()
