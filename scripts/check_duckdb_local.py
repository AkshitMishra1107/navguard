"""Exercise local DuckDB/dbt with Python network and child processes denied.

Run with the installed release Python using -I -S. The policy is active before
third-party imports. This does not invoke the blocked release orchestrator or
any cloud/API operation, and does not change machine network or privacy settings.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def deny_python_egress():
    blocked = Counter()

    def audit(event, _args):
        if event in {
            "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
            "socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg",
            "http.client.connect", "http.client.send", "subprocess.Popen",
            "os.system", "os.posix_spawn",
        }:
            blocked[event] += 1
            raise PermissionError("Local verification denies Python network access and child processes")

    sys.addaudithook(audit)
    return blocked


def main():
    if not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("Run with .venv-release/Scripts/python.exe -I -S")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy-test", action="store_true")
    args = parser.parse_args()
    blocked = deny_python_egress()
    if args.policy_test:
        import subprocess

        def connect():
            with socket.socket() as connection:
                connection.connect(("127.0.0.1", 1))

        for operation in (
            lambda: socket.getaddrinfo("example.invalid", 443),
            connect,
            lambda: subprocess.run([sys.executable, "-V"], check=True),
        ):
            try:
                operation()
            except PermissionError:
                continue
            raise AssertionError("Offline policy allowed a prohibited operation")
        print(json.dumps({"policy_test": "passed", "blocked_events": dict(blocked)}))
        return 0
    # -S deliberately avoids .pth hooks. Use this venv's actual dependency folder.
    site = Path(sys.executable).resolve().parent.parent / "Lib/site-packages"
    if not site.is_dir():
        raise SystemExit("Expected the installed Windows release environment")
    sys.path.extend([str(ROOT / "src"), str(site)])
    os.environ.update(DBT_SEND_ANONYMOUS_USAGE_STATS="false", SAM_CLI_TELEMETRY="0",
                      DO_NOT_TRACK="1", AWS_EC2_METADATA_DISABLED="true")
    import yaml

    from navguard.cloud import export_athena
    from navguard.demo import build_demo
    from navguard.evaluation import evaluate_assistant
    from navguard.presentation import content_digests, require_synthetic
    from navguard.transfer import export_tables, restore_tables
    from navguard.warehouse import SCHEMA, Warehouse

    started = datetime.now(timezone.utc)
    directory = ROOT / "data/verification" / started.strftime("duckdb-%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    database = directory / "navguard.duckdb"
    report = {"recorded_at": started.isoformat(), "completed": False, "passed": False, "dbt_started": False,
              "backend": "duckdb", "synthetic_only": True, "checks": {},
              "policy": "Python network and child processes denied before third-party imports",
              "native_extension_policy": "dbt auto-install and auto-load disabled",
              "external_services_verified": False, "end_to_end_complete": False}
    receipt = ROOT / "docs/duckdb-verification.json"

    def save():
        report["blocked_python_events"] = dict(blocked)
        receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    def record(name, passed, **detail):
        report["checks"][name] = {"passed": bool(passed), **detail}
        save()
        print(f"[{ 'PASS' if passed else 'FAIL' }] {name}", flush=True)

    save()
    try:
        db = Warehouse(database, backend="duckdb")
        try:
            demo = build_demo(db, directory)
            require_synthetic(db)
            record("fresh_pipeline", demo["runs"] == 100, runs=demo["runs"])
        finally:
            db.close()
        profile = directory / "profiles"
        profile.mkdir()
        (profile / "profiles.yml").write_text(yaml.safe_dump({"navguard": {
            "target": "local", "outputs": {"local": {"type": "duckdb", "path": str(database),
            "schema": "analytics", "threads": 2, "config_options": {
                "autoinstall_known_extensions": False, "autoload_known_extensions": False}}}}}), encoding="utf-8")
        os.environ["NAVGUARD_DB"] = str(database)
        report["dbt_started"] = True
        save()
        from dbt.cli.main import dbtRunner

        for name, command in (("dbt_build", ["build"]), ("dbt_docs", ["docs", "generate"])):
            result = dbtRunner().invoke([
                "--no-send-anonymous-usage-stats", "--no-use-colors", *command,
                "--project-dir", str(ROOT / "dbt"), "--profiles-dir", str(profile),
                "--target", "local", "--target-path", str(directory / "dbt-target"),
                "--log-path", str(directory / "dbt-logs"),
            ])
            if result.exception is not None:
                record(name, False, error_type=type(result.exception).__name__)
            else:
                statuses = Counter(str(item.status) for item in getattr(result.result, "results", []))
                record(name, result.success, results=dict(statuses))
        db = Warehouse(database, backend="duckdb")
        try:
            expected = content_digests(db)
            for format in ("csv", "parquet"):
                output = directory / f"export-{format}"
                export_tables(db, output, format)
                restored = Warehouse(directory / f"restored-{format}.duckdb", backend="duckdb")
                try:
                    restore_tables(restored, output)
                    match = content_digests(restored) == expected
                finally:
                    restored.close()
                record(f"{format}_restore", match, tables=len(expected), logical_content_match=match)
            partitioned = directory / "athena-input"
            export_athena(db, partitioned)
            counts = {}
            for table in SCHEMA:
                glob = str((partitioned / table / "**/*.parquet").resolve()).replace("'", "''")
                actual = db.rows(f"select count(*) as n from read_parquet('{glob}')")[0]["n"]
                counts[table] = actual
            record("partitioned_parquet", all(counts[t] == expected[t]["rows"] for t in SCHEMA),
                   tables=len(counts), rows=counts)
            evaluation = evaluate_assistant(db, "local", directory / "evaluation")
            correct = sum(group["correct"] for group in evaluation["groups"])
            record("local_assistant", evaluation["complete"] and correct == 48,
                   correct=correct, cases=evaluation["attempted"], evaluation_role="development_regression_set")
        finally:
            db.close()
        report["completed"] = True
        report["passed"] = all(check["passed"] for check in report["checks"].values()) and not blocked
    except Exception as exc:
        report["error_type"] = type(exc).__name__
        (directory / "error.txt").write_text(str(exc), encoding="utf-8")
        print(f"[FAIL] {type(exc).__name__}; local diagnostic retained", flush=True)
    finally:
        save()
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
