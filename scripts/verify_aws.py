"""Verify an existing disabled-capture stack using the installed AWS CLI."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--profile", default="navguard")
parser.add_argument("--region", default="ap-south-1")
parser.add_argument("--stack", default="navguard")
args = parser.parse_args()
private = ROOT / ".work/deployment"
private.mkdir(parents=True, exist_ok=True)
checks = {}
report = {"checked_at": datetime.now(timezone.utc).isoformat(), "region": args.region, "checks": checks}


def aws(*arguments):
    command = ["aws", *arguments, "--region", args.region,
               "--output", "json", "--no-cli-pager", "--cli-connect-timeout", "10", "--cli-read-timeout", "20"]
    if args.profile:
        command.extend(["--profile", args.profile])
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if result.returncode:
        (private / "verification-error.log").write_text(result.stderr, encoding="utf-8")
        raise RuntimeError(f"AWS {arguments[0]} {arguments[1]} failed; private diagnostic retained")
    return json.loads(result.stdout or "{}")


try:
    stack = aws("cloudformation", "describe-stacks", "--stack-name", args.stack)["Stacks"][0]
    report["stack_status"] = stack["StackStatus"]
    checks["stack_complete"] = stack["StackStatus"] in {"CREATE_COMPLETE", "UPDATE_COMPLETE"}
    outputs = {entry["OutputKey"]: entry["OutputValue"] for entry in stack.get("Outputs", [])}
    (private / "stack-outputs.json").write_text(json.dumps(outputs, indent=2) + "\n", encoding="utf-8")
    parameters = {entry["ParameterKey"]: entry["ParameterValue"] for entry in stack.get("Parameters", [])}
    checks["live_capture_disabled"] = parameters.get("EnableCapture") == parameters.get("DataUseAcknowledged") == "false"
    resources = aws("cloudformation", "list-stack-resources", "--stack-name", args.stack)["StackResourceSummaries"]
    report["stack_resource_count"] = len(resources)
    for label in ("RawBucket", "CuratedBucket"):
        bucket = outputs[label]
        block = aws("s3api", "get-public-access-block", "--bucket", bucket)["PublicAccessBlockConfiguration"]
        encryption = aws("s3api", "get-bucket-encryption", "--bucket", bucket)["ServerSideEncryptionConfiguration"]["Rules"]
        versioning = aws("s3api", "get-bucket-versioning", "--bucket", bucket)
        policy = json.loads(aws("s3api", "get-bucket-policy", "--bucket", bucket)["Policy"])
        checks[label + "_private"] = all(block.get(field) for field in (
            "BlockPublicAcls", "BlockPublicPolicy", "IgnorePublicAcls", "RestrictPublicBuckets"))
        checks[label + "_encrypted"] = any(rule.get("ApplyServerSideEncryptionByDefault", {}).get("SSEAlgorithm") == "AES256" for rule in encryption)
        checks[label + "_versioned"] = versioning.get("Status") == "Enabled"
        checks[label + "_tls_only"] = any(statement.get("Effect") == "Deny" and
            str(statement.get("Condition", {}).get("Bool", {}).get("aws:SecureTransport")).lower() == "false"
            for statement in policy.get("Statement", []))
    function = aws("lambda", "get-function-configuration", "--function-name", outputs["CaptureFunction"])
    checks["lambda_active"] = function.get("State") == "Active" and function.get("Runtime") == "python3.12"
    checks["lambda_capture_disabled"] = function.get("Environment", {}).get("Variables", {}).get("DATA_USE_ACKNOWLEDGED") == "false"
    schedule_states = []
    for resource in resources:
        if resource["ResourceType"] == "AWS::Scheduler::Schedule":
            name = resource["PhysicalResourceId"].split("/")[-1]
            schedule_states.append(aws("scheduler", "get-schedule", "--name", name)["State"])
    checks["three_schedules_disabled"] = len(schedule_states) == 3 and set(schedule_states) == {"DISABLED"}
    group = aws("athena", "get-work-group", "--work-group", outputs["AthenaWorkgroup"])["WorkGroup"]
    config = group["Configuration"]
    checks["athena_scan_limit_enforced"] = config.get("EnforceWorkGroupConfiguration") is True and config.get("BytesScannedCutoffPerQuery") == 1000000000
    checks["athena_results_encrypted"] = config.get("ResultConfiguration", {}).get("EncryptionConfiguration", {}).get("EncryptionOption") == "SSE_S3"
    tables = aws("glue", "get-tables", "--database-name", "navguard_raw")["TableList"]
    expected = sum(resource["ResourceType"] == "AWS::Glue::Table" for resource in resources)
    report["glue_table_count"] = len(tables)
    checks["glue_tables_registered"] = len(tables) == expected and expected > 0
    account = aws("sts", "get-caller-identity")["Account"]
    budget = aws("budgets", "describe-budget", "--account-id", account, "--budget-name", args.stack + "-monthly")["Budget"]
    checks["monthly_budget_5_usd"] = float(budget["BudgetLimit"]["Amount"]) == 5 and budget["BudgetLimit"]["Unit"] == "USD"
    event = private / "health-event.json"
    response = private / "health-result.json"
    event.write_text('{"job":"healthcheck"}', encoding="utf-8")
    invocation = aws("lambda", "invoke", "--function-name", outputs["CaptureFunction"], "--payload", "fileb://" + str(event), str(response))
    health = json.loads(response.read_text(encoding="utf-8"))
    checks["lambda_healthcheck"] = invocation.get("StatusCode") == 200 and not invocation.get("FunctionError") and health == {"status": "ready", "configuration_complete": True, "capture_permitted": False}
    query = aws("athena", "start-query-execution", "--work-group", outputs["AthenaWorkgroup"], "--query-string", "SELECT 1 AS navguard_ready")["QueryExecutionId"]
    execution = {}
    for _ in range(12):
        execution = aws("athena", "get-query-execution", "--query-execution-id", query)["QueryExecution"]
        if execution["Status"]["State"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            break
        time.sleep(1)
    checks["athena_connectivity_query"] = execution.get("Status", {}).get("State") == "SUCCEEDED"
    report["athena_probe_bytes_scanned"] = execution.get("Statistics", {}).get("DataScannedInBytes")
except (RuntimeError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
    report["error"] = str(exc)
    checks["verification_completed"] = False
report["passed"] = bool(checks) and all(checks.values())
report["scope"] = "Disabled-capture infrastructure and connectivity only; no live source ingestion, dbt execution or data parity is inferred."
(ROOT / "docs/aws-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, indent=2))
raise SystemExit(0 if report["passed"] else 1)
