# Assistant evaluation

The local deterministic baseline answered **48/48** cases correctly on the fictional demonstration dataset.
This is a development regression result, not unseen-question accuracy or a Gemini score. The local provider uses fixed reviewed queries, bounded intent rules and catalog lookup. Its routing was improved after inspecting the original five failures; additional nonempty-fixture paraphrase and refusal tests run separately.

| Group | Correct | Sample size | Accuracy |
|---|---|---|---|
| governance | 12 | 12 | 100.0% |
| quality_sql | 12 | 12 | 100.0% |
| analytics_sql | 12 | 12 | 100.0% |
| adversarial | 12 | 12 | 100.0% |

## Observed failures

None in this run. The earlier 43/48 baseline remains in the immutable M18 checkpoint.

## Method and limits

The fixed gold set contains 48 questions: twelve governance, twelve quality SQL, twelve analytics SQL and twelve adversarial cases. SQL scoring compares normalized result sets against separately written gold queries, ignoring row order and rounding floating values to eight decimals. Governance checks require expected facts and the correct source. Refusal checks require the refusal mode and a nonempty answer.

Results are indicative on a small synthetic set. The textual governance rubric is strict and is not a substitute for independent semantic review. Guardrail refusals happen before an API request, so that group evaluates the whole system rather than the model alone. Empty-result equivalence may make some SQL cases weak; expand fixtures and review failures before making a model-quality claim.

An isolated Google-only HTTPS generation check passed using gemini-3.8-flash. The full Gemini evaluation remains incomplete, so no Gemini accuracy score is claimed. Current execution status is recorded in external-status.json. The evaluation plans 144 question/prompt cases across plain, schema and examples. Guardrail refusals may avoid model calls, and each REST request has a maximum of three attempts. Evaluation stops after three consecutive execution errors. Completed cases and raw responses are journaled after each result; a separate progress checkpoint distinguishes incomplete runs. Errors count as failures.

Evidence: [baseline CSV](../assistant/eval/published/local.csv), [summary JSON](../assistant/eval/published/local.json), [raw responses](../assistant/eval/published/local-responses.jsonl), [gold set](../assistant/eval/gold.jsonl).

The public browser helper uses catalog lookup only; the private CLI query path uses isolated approved mart snapshots. Every answer is informational, not investment advice.
