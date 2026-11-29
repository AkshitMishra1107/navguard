"""Run concrete release checks; blocked capabilities are never reported as passed."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from navguard.config import ROOT
from navguard.diagnostics import diagnostics


def executable(name, package):
    filename = name + (".exe" if os.name == "nt" else "")
    local = Path(sys.executable).parent / filename
    if local.exists():
        return str(local)
    found = shutil.which(name)
    if found:
        return found
    try:
        distribution = importlib.metadata.distribution(package)
        for entry in distribution.files or []:
            if entry.name == filename:
                target = distribution.locate_file(entry)
                if target.exists():
                    return str(target)
    except importlib.metadata.PackageNotFoundError:
        pass
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--deploy", action="store_true")
    parser.add_argument("--gemini", action="store_true")
    args = parser.parse_args()
    started = datetime.now(timezone.utc)
    directory = ROOT / "data/verification" / started.strftime("%Y%m%dT%H%M%S%fZ")
    log_dir = ROOT / ".work/release-logs" / directory.name
    log_dir.mkdir(parents=True, exist_ok=True)
    results = []
    environment = os.environ.copy()
    environment.update(SAM_CLI_TELEMETRY="0", DO_NOT_TRACK="1", DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    environment["PYTHONPATH"] = str(ROOT / "src")
    backend = "sqlite" if args.offline else "duckdb"
    database = directory / f"navguard.{backend}"
    environment["NAVGUARD_DB"] = str(database)

    def mark(name, status, detail):
        results.append({"check": name, "status": status, "detail": detail})
        print(f"[{status.upper()}] {name}: {detail}", flush=True)

    def run(name, command, timeout=900):
        print(f"[RUN] {name}", flush=True)
        try:
            process = subprocess.run(
                command,
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            (log_dir / f"{name}.log").write_text(process.stdout + "\n" + process.stderr, encoding="utf-8")
            mark(
                name,
                "pass" if process.returncode == 0 else "fail",
                f"Exit code {process.returncode}; private log retained",
            )
            if process.returncode:
                print((process.stdout + process.stderr)[-2000:], flush=True)
            return process.returncode == 0
        except (OSError, subprocess.TimeoutExpired) as exc:
            mark(name, "blocked", f"{type(exc).__name__}: command could not complete")
            return False

    ruff = executable("ruff", "ruff")
    if ruff:
        run("python_lint", [ruff, "check", "src", "tests", "scripts", "ingestion"])
    else:
        mark("python_lint", "blocked", "Ruff is not installed")
    run("unit_and_fault_tests", [sys.executable, "scripts/verify.py"])
    node = shutil.which("node")
    if node:
        run("javascript_syntax", [node, "--check", "site/assets/app.js"])
    else:
        mark("javascript_syntax", "blocked", "Node.js is not installed")
    for name, script in (
        ("dbt_metadata", "scripts/generate_metadata.py"),
        ("glue_metadata", "scripts/generate_infra.py"),
    ):
        run(name, [sys.executable, script])
    demo_ok = run(
        "fresh_demo",
        [sys.executable, "-m", "navguard", "--data-dir", str(directory), "--backend", backend, "demo"],
    )
    cli = [sys.executable, "-m", "navguard", "--data-dir", str(directory), "--backend", backend]
    if demo_ok:
        run("csv_export", [*cli, "export", "--format", "csv", "--output", str(directory / "export")])
        run(
            "csv_restore",
            [
                sys.executable,
                "-m",
                "navguard",
                "--data-dir",
                str(directory / "restored"),
                "--backend",
                backend,
                "restore",
                str(directory / "export"),
            ],
        )
        run("local_assistant_evaluation", [*cli, "evaluate", "--provider", "local"])
        run("powerbi_generation", [sys.executable, "scripts/build_powerbi.py", "--db", str(database)])
        run("catalog_build", [*cli, "site"])
    if args.offline:
        mark(
            "duckdb_dbt_build", "blocked", "Offline mode uses SQLite; actual DuckDB/dbt execution is required"
        )
        mark("athena_parquet", "blocked", "DuckDB required for real Parquet output")
    elif demo_ok:
        dbt = executable("dbt", "dbt-core")
        if dbt:
            run(
                "duckdb_dbt_build",
                [dbt, "build", "--project-dir", "dbt", "--profiles-dir", "dbt", "--target", "local"],
            )
            run(
                "dbt_docs",
                [
                    dbt,
                    "docs",
                    "generate",
                    "--project-dir",
                    "dbt",
                    "--profiles-dir",
                    "dbt",
                    "--target",
                    "local",
                ],
            )
        else:
            mark("duckdb_dbt_build", "blocked", "dbt-duckdb is not installed")
        run("athena_parquet", [*cli, "cloud-export", "--output", str(directory / "input")])
    for name, package, arguments in (
        ("yaml_lint", "yamllint", ["."]),
        ("sql_lint", "sqlfluff", ["lint", "dbt/models", "dbt/tests"]),
        ("sam_validation", "aws-sam-cli", ["validate", "--template-file", "infra/template.yaml", "--lint"]),
    ):
        command_name = {"yaml_lint": "yamllint", "sql_lint": "sqlfluff", "sam_validation": "sam"}[name]
        command = executable(command_name, package)
        if command and (not args.offline or name != "sql_lint"):
            run(name, [command, *arguments])
        else:
            mark(name, "blocked", f"{command_name} and its runtime dependencies must be installed")
    from navguard.assistant import load_local_gemini_settings

    load_local_gemini_settings()
    if args.gemini and os.getenv("GEMINI_API_KEY") and demo_ok:
        run("gemini_evaluation", [*cli, "evaluate", "--provider", "gemini"], timeout=7200)
    else:
        mark("gemini_evaluation", "pending", "Requires a private API key and an explicit --gemini run")
    if args.deploy:
        gates = [r for r in results if r["status"] in ("fail", "blocked")]
        sam = executable("sam", "aws-sam-cli")
        if gates or not sam:
            mark("aws_deployment", "blocked", "Resolve implementation/toolchain checks before deployment")
        else:
            built = run("sam_build", [sam, "build", "--template-file", "infra/template.yaml"])
            if built:
                deployed = run(
                    "aws_deployment",
                    [
                        sam,
                        "deploy",
                        "--stack-name",
                        "navguard",
                        "--region",
                        "ap-south-1",
                        "--resolve-s3",
                        "--capabilities",
                        "CAPABILITY_IAM",
                        "--no-confirm-changeset",
                        "--no-fail-on-empty-changeset",
                        "--parameter-overrides",
                        "EnableCapture=false",
                        "DataUseAcknowledged=false",
                        "ReserveCaptureConcurrency=false",
                    ],
                )
                if deployed:
                    aws = shutil.which("aws")
                    if not aws or not dbt:
                        mark(
                            "athena_parity", "blocked", "AWS CLI and dbt are required for cloud verification"
                        )
                    else:
                        outputs = subprocess.run(
                            [
                                aws,
                                "cloudformation",
                                "describe-stacks",
                                "--stack-name",
                                "navguard",
                                "--region",
                                "ap-south-1",
                                "--query",
                                "Stacks[0].Outputs",
                                "--output",
                                "json",
                            ],
                            capture_output=True,
                            text=True,
                            timeout=30,
                            env=environment,
                            check=False,
                        )
                        if outputs.returncode:
                            mark(
                                "athena_parity",
                                "blocked",
                                "Could not read deployed stack outputs; verify account permissions",
                            )
                            values = {}
                        else:
                            values = {
                                entry["OutputKey"]: entry["OutputValue"]
                                for entry in json.loads(outputs.stdout)
                            }
                        if not values:
                            return save_report(started, backend, directory, results)
                        bucket = values["CuratedBucket"]
                        environment.update(
                            AWS_DEFAULT_REGION="ap-south-1",
                            NAVGUARD_ATHENA_RESULTS=f"s3://{bucket}/athena-results/",
                            NAVGUARD_DBT_DATA=f"s3://{bucket}/dbt/",
                        )
                        uploaded = run(
                            "synthetic_cloud_inputs",
                            [
                                aws,
                                "s3",
                                "sync",
                                str(directory / "input"),
                                f"s3://{bucket}/input/",
                                "--only-show-errors",
                            ],
                        )
                        if uploaded:
                            cloud = run(
                                "athena_dbt_build",
                                [
                                    dbt,
                                    "build",
                                    "--project-dir",
                                    "dbt",
                                    "--profiles-dir",
                                    "dbt",
                                    "--target",
                                    "athena",
                                ],
                            )
                            if cloud:
                                run(
                                    "athena_parity",
                                    [
                                        sys.executable,
                                        "scripts/check_parity.py",
                                        "--db",
                                        str(database),
                                        "--output",
                                        str(directory / "parity.json"),
                                    ],
                                )
    else:
        mark(
            "aws_deployment",
            "pending",
            "Use --deploy only after the toolchain checks pass; capture remains disabled",
        )
    if not any(result["check"] == "athena_parity" for result in results):
        mark(
            "athena_parity",
            "pending",
            "Needs deployed private data and both dbt targets; --deploy verifies using synthetic inputs",
        )
    mark(
        "browser_visual_review",
        "pending",
        "Browser security rejected local file URLs; manual visual review required",
    )
    mark(
        "powerbi_native_review",
        "pending",
        "Generated source bindings are tested; native open/refresh/export remains required",
    )
    mark(
        "live_evidence",
        "pending",
        "Real source permission, elapsed run history and reviewed incidents cannot be generated by a demo",
    )
    return save_report(started, backend, directory, results)


def save_report(started, backend, directory, results):
    inventory = diagnostics()
    inventory["commands"] = {name: bool(path) for name, path in inventory["commands"].items()}
    report = {
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "backend": backend,
        "verification_directory": directory.relative_to(ROOT).as_posix(),
        "inventory": inventory,
        "checks": results,
        "implementation_checks_passed": not any(r["status"] in {"fail", "blocked"} for r in results),
        "end_to_end_complete": all(r["status"] == "pass" for r in results),
    }
    (ROOT / "docs/release-status.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Release report: docs/release-status.json", flush=True)
    return 0 if report["end_to_end_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
