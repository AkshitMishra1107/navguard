"""Check Gemini with isolated startup and Google-only HTTPS egress."""

import argparse
import hashlib
import importlib.util
import json
import os
import sqlite3
import sys
import sysconfig
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE_QUESTION = "What does R-ACC-01 check?"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_fixture(path, destination):
    if not path.is_file():
        raise ValueError("Synthetic SQLite fixture is missing")
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as source:
        source.execute("BEGIN")
        if {row[0] for row in source.execute("select distinct source_kind from pipeline_runs")} != {"synthetic"}:
            raise ValueError("Gemini requires an exclusively synthetic fixture")
        with closing(sqlite3.connect(destination)) as copied:
            source.backup(copied)


def evaluation_identity(source, model):
    paths = [ROOT / "assistant/eval/gold.jsonl", ROOT / "rulebook/rules.yml", ROOT / "contracts/glossary.yml",
             *sorted((ROOT / "docs").glob("*.md")), *sorted((ROOT / "src/navguard").glob("*.py"))]
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return {"model": model, "input_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "configuration_sha256": digest.hexdigest()}


def main():
    if not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("Run with Python -I -S to disable site/user startup hooks")
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--probe", action="store_true", help="Submit one fixed rule question through the assistant")
    modes.add_argument("--evaluate", action="store_true", help="Evaluate the fixed questions against three prompt versions")
    parser.add_argument("--database", type=Path, default=ROOT / "data/demo/navguard.sqlite")
    parser.add_argument("--credential-root", type=Path, default=ROOT, help="Workspace containing the encrypted key")
    parser.add_argument("--output-dir", type=Path, help="New private output directory")
    parser.add_argument("--resume", action="store_true", help="Continue a private evaluation in its existing output directory")
    parser.add_argument("--pace-seconds", type=float, default=0, help="Pause between evaluation cases to limit request rate")
    args = parser.parse_args()
    if (args.resume and (not args.evaluate or not args.output_dir)) or not 0 <= args.pace_seconds <= 60:
        parser.error("--resume requires --evaluate and --output-dir; --pace-seconds must be between 0 and 60")

    started = datetime.now(timezone.utc)
    mode = "evaluation" if args.evaluate else "probe" if args.probe else "readiness"
    directory = args.output_dir or ROOT / "data/verification" / started.strftime("gemini-%Y%m%dT%H%M%S%fZ")
    if args.resume:
        if not (directory / "evaluation-identity.json").is_file() or not (directory / "navguard.sqlite").is_file():
            parser.error("Resume requires an initialized private evaluation directory")
    else:
        directory.mkdir(parents=True, exist_ok=False)
    output = directory / "status.json"
    report = {"checked_at": started.isoformat(), "mode": mode, "completed": False, "passed": False,
              "provider_attempted": False, "isolated_runtime": True, "destination_policy": "Google Gemini HTTPS only"}
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    guard = load_module("navguard_check_policy", ROOT / "scripts/install_runtime_guarded.py")
    guard.restrict_network(allowed_hosts={"generativelanguage.googleapis.com"})
    try:
        fixture = directory / "navguard.sqlite"
        if mode != "readiness":
            if not args.resume:
                copy_fixture(args.database, fixture)
            sys.path.insert(0, str(ROOT / "src"))
            environment = Path(sys.executable).parent.parent
            variables = {"base": str(environment)} if (environment / "pyvenv.cfg").is_file() else None
            sys.path.append(sysconfig.get_path("purelib", vars=variables))

        credentials = load_module("navguard_private_credentials", ROOT / "src/navguard/credentials.py")
        transport = load_module("navguard_google_transport", ROOT / "src/navguard/gemini.py")
        credentials.load_windows_gemini(args.credential_root)
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ValueError("Locally configured Gemini credential unavailable")
        report["provider_attempted"] = True
        model = transport.resolve_model(key, args.credential_root)
        report["model"] = model

        if args.evaluate:
            identity_path = directory / "evaluation-identity.json"
            identity = evaluation_identity(args.database, model)
            if args.resume and json.loads(identity_path.read_text(encoding="utf-8")) != identity:
                raise ValueError("Evaluation input, prompt configuration or model changed")
            if not args.resume:
                identity_path.write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")

        if mode == "readiness":
            response = transport.request_json(
                f"/models/{model}:generateContent", key,
                {"contents": [{"parts": [{"text": 'Return one JSON object: {"ready":true}'}]}],
                 "generationConfig": {"maxOutputTokens": 1024, "responseMimeType": "application/json"}},
            )
            parts = response.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            answer = json.loads("".join(part.get("text", "") for part in parts if not part.get("thought")))
            report["passed"] = isinstance(answer, dict) and answer.get("ready") is True
        else:
            from navguard.assistant import answer
            from navguard.evaluation import evaluate_assistant
            from navguard.warehouse import Warehouse

            with closing(Warehouse(fixture, backend="sqlite")) as db:
                if mode == "probe":
                    result = answer(db, PROBE_QUESTION, "gemini")
                    report["citation_verified"] = "rulebook/rules.yml" in result["citations"]
                    report["passed"] = result["mode"] == "explain" and report["citation_verified"]
                else:
                    def progress(record):
                        print(json.dumps({"case": record["id"], "version": record["version"],
                                          "passed": bool(record["passed"])}), flush=True)
                        time.sleep(args.pace_seconds)

                    summary = evaluate_assistant(db, "gemini", directory / "evaluation",
                                                 on_result=progress, resume=args.resume)
                    report.update(passed=summary["complete"], evaluation_complete=summary["complete"],
                                  attempted_cases=summary["attempted"], planned_cases=summary["planned"],
                                  correct_cases=sum(group["correct"] for group in summary["groups"]))
    except (ImportError, KeyError, IndexError, OSError, sqlite3.Error, ValueError) as error:
        report["error"] = str(error)[:240]
    finally:
        os.environ.pop("GEMINI_API_KEY", None)
        report["completed"] = True
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
