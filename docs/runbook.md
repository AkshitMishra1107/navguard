# Runbook

Preserve raw evidence first. Diagnose the control and affected scope before
changing a rule or replaying data. All commands run from the checkout root.

## Local operation

`python -m navguard demo` creates fictional evidence in `data/demo`.
`status`, `evidence`, `analytics`, `site`, `ask` and `evaluate` use that directory
by default. Put global options before the subcommand.

```powershell
python -m navguard --data-dir data/live capture --data-use-reviewed
python -m navguard --data-dir data/live reference-import private-reference.csv
python -m navguard --data-dir data/live reference-import issuer-checks.csv --independent
python -m navguard --data-dir data/live backfill --fund-house 3 --start 2026-09-01 --end 2026-11-28 --data-use-reviewed
python -m navguard --data-dir data/rebuild replay data/live/raw
python -m navguard --data-dir data/live sync-issues
```

Use real captures only after resolving DATA_NOTICE.md. Historical requests
split into inclusive windows of at most 90 days. Reference imports validate
every row before mutation and reject duplicate keys. They affect subsequent
captures, not previously immutable control results. A new run is needed to
verify a repair. Chronological replay into a new database preserves the original.
The default issue synchronization is a dry run; `--apply` updates the configured
repository using a server-side token. Do not run it against an unrelated repo.

## Alert response

| Trigger | First response | Verification |
|---|---|---|
| Unknown header / missing scheme rows | Compare private raw header with contract; inspect HTTP response | Add a reviewed contract version and replay into a fresh database |
| Missing category/fund house context | Inspect the preceding source headings | Confirm no fund house leaks across category boundaries |
| Volume break | Compare prior 14 daily counts, source scope and file size | Run the complete file; retain the truncated capture |
| NAV/ISIN invalidity | Inspect raw values and expected identifiers | Fix parsing or obtain corrected source; do not silently edit raw bytes |
| Restatement | Compare same scheme/date across captures and historical reference | Retain both observations and record the revision |
| Historical mismatch | Check universe coverage, capture times and revisions | Reimport a bounded verified reference and capture again |
| Heartbeat overdue | Check capture schedule, Lambda logs, Actions and state update | Successful live capture and full processing must be recent |
| Athena parity break | Compare model counts and NAV totals using saved query ID | Repair mappings or types; do not advance heartbeat |

Critical suppresses publication; High/Medium synchronize as tickets; Low stays
in the local backlog. Repeated failures increment the same incident key. Each
measured pass increments its recovery streak; a skipped check resets it.
Three measured passes close it unless a steward accepted an exception.

## Steward triage

Find an incident key with `python -m navguard incident list`. Record review with
`incident triage --key KEY --root-cause "parser bug" --reason "review notes"`.
Use `incident accept --key KEY --reason "reviewed exception"` to prevent automatic
closure, and `incident revoke --key KEY --reason "exception ended"` to resume
verification. All actions are audited. The GitHub synchronizer also honors the
`accepted-exception` issue label and publishes live metadata without raw values.

Record root cause as `source change`, `source error`, `parser bug`, `rule too
strict` or `unknown`. Evidence includes rule, scope, run IDs, dates, impact,
resolution and reviewer. Use parameterized database changes through a reviewed
maintenance script; no public assistant mutation path exists. Real source
incidents require actual source evidence and review, not a synthetic drill.

## Failure recovery

Restore the last versioned S3 state to a separate private path, verify hashes,
then replay captures in chronological order. Never overwrite or hand-edit the
source evidence. A failed run records its error after rolling back partial
transformations. Failed raw checksums stop before loading. Export all tables
and the evidence ledger before cloud teardown.
