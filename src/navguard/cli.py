from __future__ import annotations

import argparse
import functools
import importlib.util
import json
import os
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from navguard.analytics import refresh_analytics
from navguard.capture import capture_bytes, fetch
from navguard.config import ROOT, contract
from navguard.demo import build_demo
from navguard.evidence import ledger
from navguard.pipeline import heartbeat, process_capture, record_capture_failure
from navguard.warehouse import Warehouse


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NAVGuard governed NAV platform")
    p.add_argument("--data-dir", type=Path, default=Path("data/demo"))
    p.add_argument("--db", type=Path)
    p.add_argument("--backend", choices=["auto", "duckdb", "sqlite"], default="auto")
    commands = p.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Build a fictional, offline dataset without keys")
    demo.add_argument("--days", type=int, default=100)
    demo.add_argument("--end", type=date.fromisoformat, default=date(2026, 11, 28))
    capture = commands.add_parser("capture", help="Fetch and process one live file (private storage)")
    capture.add_argument("--data-use-reviewed", action="store_true", required=True)
    capture.add_argument("--url", default=contract()["source"])
    process = commands.add_parser("process", help="Replay one captured metadata JSON file")
    process.add_argument("metadata", type=Path)
    replay = commands.add_parser("replay", help="Replay immutable captures in chronological order")
    replay.add_argument("raw_root", type=Path)
    commands.add_parser("analytics")
    site = commands.add_parser("site")
    site.add_argument("--output", type=Path, default=ROOT / "site/public")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--directory", type=Path, default=ROOT / "site/public")
    commands.add_parser("status")
    trace = commands.add_parser("trace-nav", help="Explain a NAV's capture, correction and quality history")
    trace.add_argument("scheme_code")
    trace.add_argument("--date", required=True, dest="valuation_date")
    trace.add_argument("--as-of", help="Timezone-aware cutoff for completed captures and processing")
    commands.add_parser("evidence")
    commands.add_parser("heartbeat")
    commands.add_parser("doctor")
    cloud_export = commands.add_parser("cloud-export")
    cloud_export.add_argument("--output", type=Path, default=Path("exports/input"))
    export = commands.add_parser("export")
    export.add_argument("--format", choices=["csv", "parquet", "jsonl"], default="csv")
    export.add_argument("--output", type=Path, default=Path("exports"))
    restore = commands.add_parser("restore")
    restore.add_argument("input", type=Path)
    ref = commands.add_parser("reference-import")
    ref.add_argument("csv", type=Path)
    ref.add_argument("--independent", action="store_true")
    history = commands.add_parser("backfill")
    history.add_argument("--fund-house", type=int, required=True)
    history.add_argument("--start", type=date.fromisoformat, required=True)
    history.add_argument("--end", type=date.fromisoformat, required=True)
    history.add_argument("--data-use-reviewed", action="store_true", required=True)
    assistant = commands.add_parser("ask")
    assistant.add_argument("question")
    assistant.add_argument("--provider", choices=["local", "gemini"], default="local")
    assistant.add_argument("--prompt-version", choices=["plain", "schema", "examples"], default="examples")
    evaluation = commands.add_parser("evaluate")
    evaluation.add_argument("--provider", choices=["local", "gemini"], default="local")
    evaluation.add_argument("--output", type=Path, default=Path("assistant/eval/results"))
    issues = commands.add_parser("sync-issues")
    issues.add_argument("--apply", action="store_true", help="Actually update GitHub Issues")
    incident = commands.add_parser("incident")
    incident.add_argument("action", choices=["list", "triage", "accept", "revoke"])
    incident.add_argument("--key")
    incident.add_argument("--reason", default="")
    incident.add_argument(
        "--root-cause",
        default="unknown",
        choices=["source change", "source error", "parser bug", "rule too strict", "unknown"],
    )
    return p


def main():
    args = parser().parse_args()
    if args.command == "doctor":
        from navguard.assistant import load_local_gemini_settings
        from navguard.diagnostics import diagnostics

        load_local_gemini_settings()
        print(
            json.dumps(
                {
                    **diagnostics(),
                    "gemini_key_present": bool(os.getenv("GEMINI_API_KEY")),
                    "project_root": str(ROOT),
                },
                indent=2,
            )
        )
        return
    if args.command == "serve":
        if not (args.directory / "index.html").exists():
            raise SystemExit("Build the site first: python -m navguard site")
        handler = functools.partial(SimpleHTTPRequestHandler, directory=str(args.directory.resolve()))
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        print(f"NAVGuard catalog: http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return
    suffix = "sqlite" if args.backend == "sqlite" or importlib.util.find_spec("duckdb") is None else "duckdb"
    db = Warehouse(args.db or args.data_dir / f"navguard.{suffix}", backend=args.backend)
    try:
        result = dispatch(args, db)
        if result is not None:
            print(json.dumps(result, indent=2, default=str, allow_nan=False))
    finally:
        db.close()


def dispatch(args, db: Warehouse):
    if args.command == "trace-nav":
        from navguard.lineage import trace_nav

        return trace_nav(db, args.scheme_code, args.valuation_date, as_of=args.as_of)
    if args.command == "demo":
        from navguard.catalog import build_site

        result = build_demo(db, args.data_dir, args.days, args.end)
        result["site"] = str(build_site(db, ROOT / "site/public"))
        (args.data_dir / "demo-manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    if args.command == "capture":
        if args.data_dir.resolve() == Path("data/demo").resolve() and args.db is None:
            raise ValueError("Use --data-dir data/live to isolate live data from the demonstration")
        if db.rows("select run_id from pipeline_runs where source_kind<>'live' limit 1"):
            raise ValueError("Live capture requires a separate live database")
        trigger = "scheduled" if os.getenv("GITHUB_EVENT_NAME") == "schedule" else "manual"
        try:
            body, status = fetch(args.url)
        except Exception as exc:
            record_capture_failure(
                db, error=f"Source capture failed: {type(exc).__name__}", trigger_kind=trigger
            )
            raise
        metadata = capture_bytes(
            body, args.data_dir, source_kind="live", url=args.url, status=status, trigger_kind=trigger
        )
        result = process_capture(db, metadata)
        refresh_analytics(db)
        return result
    if args.command == "process":
        return process_capture(db, json.loads(args.metadata.read_text(encoding="utf-8")))
    if args.command == "replay":
        captures = []
        for path in args.raw_root.rglob("*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            if {"run_id", "fetched_at", "sha256", "raw_path"} <= record.keys():
                if not Path(record["raw_path"]).exists():
                    record["raw_path"] = str(path.with_suffix(".txt"))
                record["trigger_kind"] = "replay"
                captures.append(record)
        if not captures:
            raise ValueError("No capture metadata found")
        runs = [
            process_capture(
                db, record, processed_at=__import__("datetime").datetime.fromisoformat(record["fetched_at"])
            )
            for record in sorted(captures, key=lambda r: (r["fetched_at"], r["run_id"]))
        ]
        return {
            "replayed": len(runs),
            "backend": db.backend,
            "note": "Replay latency reflects recorded capture time; it is not live SLA evidence",
        }
    if args.command == "analytics":
        return {"analytics_rows": refresh_analytics(db)}
    if args.command == "site":
        from navguard.catalog import build_site

        return {"site": str(build_site(db, args.output))}
    if args.command == "status":
        return {
            "backend": db.backend,
            "database": str(db.path),
            "latest_run": db.rows("select * from pipeline_runs order by fetched_at desc limit 1"),
            "incidents": db.rows(
                "select severity,status,count(*) as count from dq_incidents group by severity,status"
            ),
        }
    if args.command == "evidence":
        return ledger(db)
    if args.command == "heartbeat":
        result = heartbeat(db)
        print(json.dumps(result, indent=2))
        if not result["healthy"]:
            raise SystemExit(1)
        return None
    if args.command == "export":
        from navguard.transfer import export_tables

        return export_tables(db, args.output, args.format)
    if args.command == "restore":
        from navguard.transfer import restore_tables

        return restore_tables(db, args.input)
    if args.command == "cloud-export":
        from navguard.cloud import export_athena

        return export_athena(db, args.output)
    if args.command in ("reference-import", "backfill"):
        from navguard.backfill import backfill, import_reference

        if args.command == "backfill" and (
            args.data_dir.resolve() == Path("data/demo").resolve()
            or db.rows("select run_id from pipeline_runs where source_kind<>'live' limit 1")
        ):
            raise ValueError("Live backfill requires --data-dir data/live and a separate database")
        count = (
            import_reference(db, args.csv, args.independent)
            if args.command == "reference-import"
            else backfill(db, args.data_dir, args.fund_house, args.start, args.end)
        )
        return {
            "reference_rows": count,
            "note": "Run a new capture to evaluate controls against the imported evidence",
        }
    if args.command == "ask":
        from navguard.assistant import answer

        return answer(db, args.question, args.provider, args.prompt_version)
    if args.command == "evaluate":
        from navguard.evaluation import evaluate_assistant

        return evaluate_assistant(db, args.provider, args.output)
    if args.command == "sync-issues":
        if not args.apply:
            return {
                "dry_run": True,
                "incidents": db.rows(
                    "select rule_id,scope,severity,status from dq_incidents where severity<>'Low'"
                ),
            }
        from navguard.incidents import GitHubIssues

        return GitHubIssues(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]).sync(db)
    if args.command == "incident":
        if args.action == "list":
            return db.rows(
                "select incident_key,rule_id,scope,severity,status,root_cause from dq_incidents order by first_seen desc"
            )
        from navguard.incidents import steward_action

        return steward_action(db, args.key, args.action, args.reason, args.root_cause)
    raise ValueError(f"Unknown command: {args.command}")
