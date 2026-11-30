"""Publish measured local and verified hosted evaluation results."""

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
gemini_path = destination / "gemini.json"
gemini = json.loads(gemini_path.read_text(encoding="utf-8")) if gemini_path.is_file() else None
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
    "Guardrail refusals may happen before an API call. Each REST request has at most three attempts. Rejected SQL is graded as a failure. Three successive transport or unexpected execution errors pause the run, which can resume from its private journal.",
    "",
    "Evidence: [baseline CSV](../assistant/eval/published/local.csv), [summary JSON](../assistant/eval/published/local.json), [raw responses](../assistant/eval/published/local-responses.jsonl), [gold set](../assistant/eval/gold.jsonl).",
    "",
    "The public browser helper uses catalog lookup only; the private CLI query path uses isolated approved mart snapshots. Every answer is informational, not investment advice.",
]
if gemini is not None:
    planned = len(gold) * 3
    if (
        gemini["data_provenance"] != ["synthetic"] or not gemini["complete"]
        or gemini["attempted"] != planned or gemini["planned"] != planned
    ):
        raise ValueError("A hosted score requires all planned cases on the synthetic fixture")
    lines += [
        "", "## Gemini benchmark", "",
        f"**{gemini['model']}** scored **{gemini['correct']}/{planned}** across plain, schema and examples prompts on the same 48-question fixture. The score measures the combined assistant on this fixed development set.",
        "", "| Prompt | Correct | Cases | Accuracy |", "|---|---:|---:|---:|",
    ]
    for version, group in gemini["versions"].items():
        correct, cases = group["correct"], group["sample_size"]
        lines.append(f"| {version} | {correct} | {cases} | {correct / cases:.1%} |")
    lines += ["", "| Failure category | Cases |", "|---|---:|"]
    for category, count in sorted(gemini["failure_categories"].items()):
        lines.append(f"| {category.replace('_', ' ')} | {count} |")
    lines += [
        "", "The published files include a score for each case and summarize failure categories. Raw provider responses stay in the private run directory.",
        "", "[Case scores](../assistant/eval/published/gemini.csv) · [Grouped results](../assistant/eval/published/gemini.json) · [Execution notes](gemini-execution.md)",
    ]
else:
    lines += ["", "The full Gemini benchmark remains incomplete. [Gemini execution status](gemini-execution.md)"]
(ROOT / "docs/eval-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
