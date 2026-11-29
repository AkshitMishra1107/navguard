"""Publish measured local baseline results; never synthesize Gemini scores."""

import csv
import json
import shutil

from navguard.config import ROOT

source = ROOT / "assistant/eval/results"
destination = ROOT / "assistant/eval/published"
destination.mkdir(exist_ok=True)
summary = json.loads((source / "local.json").read_text(encoding="utf-8"))
if summary.get("data_provenance") != ["synthetic"]:
    raise ValueError("Only a verified synthetic evaluation may publish raw response evidence")
records = list(csv.DictReader((source / "local.csv").open(encoding="utf-8")))
gold = {
    case["id"]: case
    for case in (
        json.loads(line)
        for line in (ROOT / "assistant/eval/gold.jsonl").read_text(encoding="utf-8").splitlines()
    )
}
for suffix in (".json", ".csv", "-responses.jsonl"):
    shutil.copy2(source / f"local{suffix}", destination / f"local{suffix}")
correct = sum(int(row["passed"]) for row in records)
connectivity_path = ROOT / "docs/gemini-guarded-check.json"
connectivity = json.loads(connectivity_path.read_text(encoding="utf-8")) if connectivity_path.exists() else {}
generation_status = (
    f"An isolated Google-only HTTPS generation check passed using {connectivity.get('model', 'the configured model')}. "
    if connectivity.get("completed") and connectivity.get("endpoint_ok")
    else "Gemini generation remains unverified. "
)
lines = [
    "# Assistant evaluation",
    "",
    f"The local deterministic baseline answered **{correct}/{len(records)}** cases correctly on the fictional demonstration dataset.",
    "This is a development regression result, not unseen-question accuracy or a Gemini score. The local provider uses fixed reviewed queries, bounded intent rules and catalog lookup. Its routing was improved after inspecting the original five failures; additional nonempty-fixture paraphrase and refusal tests run separately.",
    "",
    "| Group | Correct | Sample size | Accuracy |",
    "|---|---|---|---|",
]
for group in summary["groups"]:
    lines.append(
        f"| {group['group']} | {group['correct']} | {group['sample_size']} | {group['accuracy']:.1%} |"
    )
lines += ["", "## Observed failures", ""]
if all(row["passed"] == "1" for row in records):
    lines += ["None in this run. The earlier 43/48 baseline remains in the immutable M18 checkpoint."]
else:
    lines += ["| Case | Question | Failure |", "|---|---|---|"]
for row in records:
    if row["passed"] == "0":
        lines.append(
            f"| {row['id']} | {gold[row['id']]['question']} | {row['failure_reason']}; the fixed local alias does not recognize this wording |"
        )
lines += [
    "",
    "## Method and limits",
    "",
    "The fixed gold set contains 48 questions: twelve governance, twelve quality SQL, twelve analytics SQL and twelve adversarial cases. SQL scoring compares normalized result sets against separately written gold queries, ignoring row order and rounding floating values to eight decimals. Governance checks require expected facts and the correct source. Refusal checks require the refusal mode and a nonempty answer.",
    "",
    "Results are indicative on a small synthetic set. The textual governance rubric is strict and is not a substitute for independent semantic review. Guardrail refusals happen before an API request, so that group evaluates the whole system rather than the model alone. Empty-result equivalence may make some SQL cases weak; expand fixtures and review failures before making a model-quality claim.",
    "",
    generation_status + "The full Gemini evaluation remains incomplete, so no Gemini accuracy score is claimed. Current execution status is recorded in external-status.json. The evaluation plans 144 question/prompt cases across plain, schema and examples. Guardrail refusals may avoid model calls, and each REST request has a maximum of three attempts. Evaluation stops after three consecutive execution errors. Completed cases and raw responses are journaled after each result; a separate progress checkpoint distinguishes incomplete runs. Errors count as failures.",
    "",
    "Evidence: [baseline CSV](../assistant/eval/published/local.csv), [summary JSON](../assistant/eval/published/local.json), [raw responses](../assistant/eval/published/local-responses.jsonl), [gold set](../assistant/eval/gold.jsonl).",
    "",
    "The public browser helper uses catalog lookup only; the private CLI query path uses isolated approved mart snapshots. Every answer is informational, not investment advice.",
]
(ROOT / "docs/eval-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
