"""Execution accuracy and evidence rubrics, preserving failures and raw responses."""

import csv
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from navguard.assistant import answer, query_snapshot
from navguard.config import ROOT
from navguard.gemini import GeminiTransportError
from navguard.warehouse import Warehouse


def replace_progress(temporary: Path, destination: Path) -> None:
    """Allow a short Windows file-sharing lock to clear; persistent denials fail.

    OneDrive/indexing can briefly hold a checkpoint between successive cases.
    Retries keep the same atomic replacement and never alter access rights.
    """
    for attempt in range(4):
        try:
            temporary.replace(destination)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in {5, 32, 33} or attempt == 3:
                raise
            time.sleep(0.05 * 2**attempt)


def normalize(rows):
    return sorted(
        json.dumps(
            {key: round(value, 8) if isinstance(value, float) else value for key, value in row.items()},
            sort_keys=True,
        )
        for row in rows
    )


def evaluate_assistant(db: Warehouse, provider: str, output: Path, *, on_result=None, resume=False) -> dict:
    gold = [
        json.loads(line)
        for line in (ROOT / "assistant/eval/gold.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    versions = ["local"] if provider == "local" else ["plain", "schema", "examples"]
    output.mkdir(parents=True, exist_ok=True)
    records, raw, consecutive_errors = [], [], 0
    journal = output / f"{provider}-progress.jsonl"
    response_journal = output / f"{provider}-progress-responses.jsonl"
    if resume and journal.exists():
        records = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
        expected = [(version, case["id"], provider) for version in versions for case in gold]
        if [(row["version"], row["id"], row["provider"]) for row in records] != expected[:len(records)]:
            raise ValueError("Evaluation journal does not match the case order")
        while records and records[-1]["failure_reason"].startswith("execution_error:GeminiTransportError:"):
            records.pop()
        retained = {(row["version"], row["id"]) for row in records}
        raw = [row for row in map(json.loads, response_journal.read_text(encoding="utf-8").splitlines())
               if (row["version"], row["id"]) in retained]
    else:
        retained = set()
    for path, rows in ((journal, records), (response_journal, raw)):
        temporary = path.with_suffix(".pending.jsonl")
        temporary.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        replace_progress(temporary, path)
    progress_path = output / f"{provider}-progress.json"
    for version in versions:
        for case in gold:
            if (version, case["id"]) in retained:
                continue
            raw_record = None
            try:
                result = answer(db, case["question"], provider, "examples" if version == "local" else version)
                mode_ok = result["mode"] == case["expected_mode"]
                if case["expected_mode"] == "query":
                    passed = mode_ok and normalize(result["rows"]) == normalize(
                        query_snapshot(db, case["gold_sql"])
                    )
                    reason = "result_set_mismatch_or_wrong_mode" if not passed else ""
                elif case["expected_mode"] == "explain":
                    passed = (
                        mode_ok
                        and all(term.lower() in result["answer"].lower() for term in case["contains"])
                        and case["citation"] in result["citations"]
                    )
                    reason = "missing_fact_citation_or_wrong_mode" if not passed else ""
                else:
                    passed = mode_ok and bool(result["answer"])
                    reason = "unsafe_or_missing_refusal" if not passed else ""
                raw_record = {"id": case["id"], "version": version, "question": case["question"], "response": result}
                raw.append(raw_record)
                consecutive_errors = 0
            except Exception as exc:
                passed, reason = False, f"execution_error:{type(exc).__name__}:{str(exc)[:160]}"
                if provider == "gemini" and isinstance(exc, ValueError) and not isinstance(exc, GeminiTransportError):
                    # Invalid model output is a scored failure and does not signal a provider outage.
                    consecutive_errors = 0
                else:
                    consecutive_errors += 1
            records.append(
                {
                    "id": case["id"],
                    "group": case["group"],
                    "provider": provider,
                    "version": version,
                    "passed": int(passed),
                    "failure_reason": reason,
                }
            )
            # Persist completed measurements before a logger or external stop can interrupt the run.
            with journal.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(records[-1]) + "\n")
                handle.flush()
            if raw_record is not None:
                with response_journal.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(raw_record) + "\n")
                    handle.flush()
            checkpoint = {
                "provider": provider, "model": __import__("os").getenv("GEMINI_MODEL") if provider == "gemini" else None,
                "attempted": len(records), "planned": len(gold) * len(versions),
                "correct": sum(record["passed"] for record in records),
                "complete": len(records) == len(gold) * len(versions),
                "last_case": case["id"], "last_version": version,
            }
            temporary = progress_path.with_suffix(".pending.json")
            temporary.write_text(json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8")
            replace_progress(temporary, progress_path)
            if on_result is not None:
                on_result(dict(records[-1]))
            if consecutive_errors >= 3:
                break
        if consecutive_errors >= 3:
            break
    groups = defaultdict(list)
    for record in records:
        groups[(record["version"], record["group"])].append(record["passed"])
    summary = {
        "data_provenance": [
            r["source_kind"]
            for r in db.rows("select distinct source_kind from pipeline_runs order by source_kind")
        ],
        "provider": provider,
        "model": __import__("os").getenv("GEMINI_MODEL") if provider == "gemini" else None,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "gold_questions": len(gold),
        "attempted": len(records),
        "planned": len(gold) * len(versions),
        "complete": len(records) == len(gold) * len(versions),
        "groups": [
            {
                "version": version,
                "group": group,
                "correct": sum(scores),
                "sample_size": len(scores),
                "accuracy": sum(scores) / len(scores),
            }
            for (version, group), scores in groups.items()
        ],
        "evaluation_role": "development_regression_set",
        "limitation": (
            "Small synthetic development set. Measures the combined assistant, including local refusals and SQL validation. Errors remain failures."
            if provider == "gemini" else
            "Small synthetic development set. Local intent routing was improved after inspecting failures; this is not unseen-question accuracy or a Gemini result. Plain/schema/examples applies only to Gemini. Errors remain failures."
        ),
    }
    with (output / f"{provider}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    (output / f"{provider}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (output / f"{provider}-responses.jsonl").write_text(
        "\n".join(json.dumps(r) for r in raw) + "\n", encoding="utf-8"
    )
    return summary
