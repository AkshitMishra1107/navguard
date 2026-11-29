# Steward assistant

The browser helper answers rule/glossary lookups without network calls. The
private CLI adds approved SQL queries and optional Gemini generation.

```powershell
python -m navguard ask "What does R-ACC-01 check?"
python -m navguard ask "Show open incidents"
python -m navguard ask "Summarize incident evidence"
```

For Gemini, set `GEMINI_API_KEY` and `GEMINI_MODEL` in your process environment
or secret manager, then use `--provider gemini`. No key was configured in this
session. Select a currently available model from your AI Studio account; the
project does not assume an old model remains available. The REST adapter uses
`generateContent` with structured JSON, a bounded prompt, zero temperature and
an output-token limit. It has not been API-tested here.

The SQL runtime builds an isolated snapshot of six approved marts; generated
text never runs on the operations database. SQLite parses the full wrapped
SELECT. Its authorizer and query-only mode deny writes, raw/hidden tables,
attachment, external functions and recursive queries. Results are capped at
100 rows and execution at three seconds. Snapshot capacity is bounded at
2,000,000 rows per referenced mart, streamed into a private temporary file;
exceeding it fails visibly rather than truncating data. Unreferenced marts are
not copied, and temporary files are removed after each query.
Audit rows record question, statement, outcome, provider and result size.

Explanations must cite retrieved governance files. Summaries are marked drafts
and require human review; the assistant never posts them automatically. The
CLI is private; a future hosted endpoint would require authentication, rate
limits and a spend budget before deployment.

Run `evaluate --provider local` for the reproducible deterministic baseline.
Run `evaluate --provider gemini` for all three prompt versions after configuring
credentials. See [evaluation report](../docs/eval-report.md) for observed failures.
