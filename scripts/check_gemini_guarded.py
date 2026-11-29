"""Check Gemini with isolated startup and Google-only HTTPS egress.

The request sends a fixed readiness prompt. Local credentials are loaded only
after the destination policy is active; neither key nor response text is logged.
"""

import argparse
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import sysconfig
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("Run with Python -I -S to disable site/user startup hooks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate", action="store_true", help="Evaluate all fixed questions against three prompt versions")
    args = parser.parse_args()
    guard = load_module("navguard_check_policy", ROOT / "scripts/install_runtime_guarded.py")
    guard.restrict_network(allowed_hosts={"generativelanguage.googleapis.com"})
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "completed": False,
              "endpoint_ok": False, "isolated_runtime": True, "destination_policy": "Google Gemini HTTPS only"}
    output = ROOT / ("docs/gemini-evaluation-status.json" if args.evaluate else "docs/gemini-guarded-check.json")
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    try:
        credentials = load_module("navguard_private_credentials", ROOT / "src/navguard/credentials.py")
        transport = load_module("navguard_google_transport", ROOT / "src/navguard/gemini.py")
        credentials.load_windows_gemini(ROOT)
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ValueError("Locally configured Gemini credential unavailable")
        model = transport.resolve_model(key, ROOT)
        report["model"] = model
        if args.evaluate:
            sys.path.insert(0, str(ROOT / "src"))
            sys.path.append(sysconfig.get_path("purelib"))
            from navguard.evaluation import evaluate_assistant
            from navguard.presentation import require_synthetic
            from navguard.warehouse import Warehouse

            directory = ROOT / "data/verification" / datetime.now(timezone.utc).strftime("gemini-%Y%m%dT%H%M%S%fZ")
            directory.mkdir(parents=True)
            source = sqlite3.connect(f"file:{(ROOT / 'data/demo/navguard.sqlite').as_posix()}?mode=ro", uri=True)
            destination = sqlite3.connect(str(directory / "navguard.sqlite"))
            try:
                if {row[0] for row in source.execute("select distinct source_kind from pipeline_runs")} != {"synthetic"}:
                    raise ValueError("Evaluation requires exclusively synthetic input")
                source.backup(destination)
            finally:
                destination.close()
                source.close()
            db = Warehouse(directory / "navguard.sqlite", backend="sqlite")
            try:
                require_synthetic(db)
                def progress(record):
                    print(json.dumps({"case": record["id"], "version": record["version"],
                                      "passed": bool(record["passed"])}), flush=True)
                summary = evaluate_assistant(db, "gemini", directory / "evaluation", on_result=progress)
            finally:
                db.close()
            published = ROOT / "assistant/eval/published"
            published.mkdir(exist_ok=True)
            for suffix in (".json", ".csv"):
                shutil.copyfile(directory / "evaluation" / f"gemini{suffix}", published / f"gemini{suffix}")
            report.update(evaluation_complete=summary["complete"],
                          attempted_cases=summary["attempted"], planned_cases=summary["planned"],
                          correct_cases=sum(group["correct"] for group in summary["groups"]),
                          groups=summary["groups"])
        else:
            response = transport.request_json(
            f"/models/{model}:generateContent", key,
            {"contents": [{"parts": [{"text": 'Return one JSON object: {"ready":true}'}]}],
             "generationConfig": {"maxOutputTokens": 1024, "responseMimeType": "application/json"}},
            )
            report["endpoint_responded"] = True
            parts = response.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            answer = json.loads("".join(part.get("text", "") for part in parts if not part.get("thought")))
            report["endpoint_ok"] = isinstance(answer, dict) and answer.get("ready") is True
    except (ValueError, KeyError, IndexError, OSError) as error:
        report["error"] = str(error)[:240]
    finally:
        os.environ.pop("GEMINI_API_KEY", None)
        if args.evaluate:
            report.pop("endpoint_ok", None)
        report["completed"] = True
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    succeeded = report.get("evaluation_complete", False) if args.evaluate else report.get("endpoint_ok", False)
    raise SystemExit(0 if succeeded else 1)


if __name__ == "__main__":
    main()
