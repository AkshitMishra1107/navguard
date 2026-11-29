# NAVGuard

**A data trust workspace for Indian mutual fund NAVs.** Capture source bytes,
enforce a contract, reconcile every layer, investigate incidents, and attach
measured trust to every analytics window.

The public demonstration uses fictional data. It runs without AWS or API keys.
The live source adapter is implemented, but persistent AMFI capture and public
derived outputs require a data-use review; see [DATA_NOTICE.md](DATA_NOTICE.md).

## Start on Windows

To install all project tools without running APIs or deployment:

```powershell
.\scripts\complete.ps1 -InstallOnly
```

This uses the project's `.venv-release` environment, includes presentation
dependencies, runs `pip check`, and writes an actual installed-version receipt
only after installation and consistency checks succeed. Python, Git, Node,
AWS CLI and Power BI are already present on the original PC. The user has
completed this installation successfully; exact versions and the dependency
check are recorded in [toolchain installation](docs/toolchain-installation.json).

For the remaining access setup, see [access-setup.md](docs/access-setup.md).
The complete verification workflow is `./scripts/complete.ps1`; it installs an
isolated toolchain and records each passed, failed or blocked gate in
[release-status.json](docs/release-status.json). Add `-Gemini` for the configured
API evaluation or `-Deploy` for the disabled-capture AWS stack and synthetic
Athena verification. Existing source and data are preserved.
The latest AWS authentication/deployment changes after that local release run
are recorded separately in [external status](docs/external-status.json).

## Demonstration assets

- [Three-minute narrated CLI walkthrough](output/video/NAVGuard_CLI_Demo.mp4)
- [Nine-page demonstration review](output/pdf/NAVGuard_Demonstration_Review.pdf)
- [Captions](output/video/NAVGuard_CLI_Demo.srt) and [narration text](output/video/NAVGuard_CLI_Demo.md)
- [Recorded command evidence](docs/media/demo-evidence.json) and [media checks](docs/media/build-status.json)
- [Project overview](docs/project-overview.md) and [NAV audit trail](docs/nav-audit-trail.md)

These assets show actual local command responses and fictional data. The JSONL
export rebuild matches all 15 tables by logical content. They are rendered
presentation assets; browser and native Power BI acceptance remain pending.
The video and review PDF retain the M12 recorded edition. The later NAV audit
trail and guarded Gemini readiness result are documented separately.

From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,dbt]"
.\.venv\Scripts\python.exe -m navguard --backend duckdb demo
.\.venv\Scripts\python.exe -m navguard serve
```

Open **http://127.0.0.1:8000**. Seven views cover the scorecard, source health,
fund explorer, eligible category rankings, incidents, governance catalog and
documentation assistant. Or use `./scripts/start.ps1` with the existing setup.
`demo` creates 100 synthetic daily captures, twelve fictional schemes, three
deliberate fault drills, and 30/90/365/1095-day analytics windows. Horizons
without enough history stay unavailable. Re-running `demo` on an existing
database stops; choose another `--data-dir` to preserve your previous work.

On macOS/Linux, use `.venv/bin/python` in place of the Windows path.

## Available in this workspace

The release environment now has DuckDB, both dbt adapters, SAM CLI and the
validation tools. Native DuckDB tests verify capture processing, schema
migration, partitioned Parquet, and complete CSV/JSONL/Parquet restoration.
The original 100-capture demonstration remains in the SQLite database; the
older `.venv` commands below continue to use that environment. The broader
DuckDB/dbt acceptance run was interrupted by automatic approval review before
reaching dbt, so model execution and Athena parity remain unverified.

```powershell
.\.venv\Scripts\python.exe -m navguard --backend sqlite status
.\.venv\Scripts\python.exe -m navguard site
.\.venv\Scripts\python.exe -m navguard serve
```

For a fresh DuckDB build in the installed release environment:

```powershell
.\.venv-release\Scripts\python.exe -m navguard --data-dir data/duckdb-demo --backend duckdb demo
$env:NAVGUARD_DB = (Resolve-Path data/duckdb-demo/navguard.duckdb).Path
.\.venv-release\Scripts\dbt.exe build --project-dir dbt --profiles-dir dbt --target local
.\.venv-release\Scripts\dbt.exe docs generate --project-dir dbt --profiles-dir dbt --target local
.\.venv-release\Scripts\python.exe -m navguard --data-dir data/duckdb-demo site
```

## What is implemented

- Byte-preserving private captures with hashes, provenance and chronological replay.
- Per-NAV evidence trails with corrections, failed controls and historical cutoffs.
- A state machine for both documented six-column and eight-column daily layouts,
  quarantined rejects, and an explicit line-accounting identity.
- **42 controls across six dimensions**, weighted trust with coverage, three
  reconciliations and optional independent issuer references.
- Natural scheme keys, historical classifications, date-grained NAV observations,
  NAV restatement detection and lineage in dbt.
- Incident de-duplication, three-pass recovery, accepted exceptions, heartbeat
  detection, and an explicit GitHub Issues synchronizer.
- Growth-only returns, CAGR, volatility, drawdown, rolling-year statistics,
  eligible category rankings and aligned Direct/Regular comparisons.
- A standalone catalog; real NAV series and raw evidence values are excluded
  from live public bundles.
- A grounded private assistant with an isolated read-only SQL engine; a fixed
  **48-question evaluation**, a local baseline and an optional Gemini path.
- SAM infrastructure, OIDC role templates, partition-projected Parquet sources,
  and GitHub workflows for CI, processing, deployment, incidents and Pages.

## Recovery verification

The recovered Linux workspace can verify the synthetic SQLite pipeline without
cloud credentials or a web server:

```bash
PYTHONPATH=src python scripts/check_portable.py
```

This creates a fresh 100-capture fixture, exercises nine CLI operations,
compares all 15 rebuilt tables, evaluates the local assistant and generates
five-page Power BI source. Missing documentation-renderer dependencies are
reported as blocked. [Recovery details](docs/recovery.md) distinguish this run
from the earlier Windows tests and the remaining external acceptance checks.

## Test and inspect

```powershell
.\.venv-release\Scripts\python.exe scripts/verify.py
.\.venv\Scripts\python.exe -m navguard evidence
.\.venv\Scripts\python.exe -m navguard ask "What does R-ACC-01 check?"
.\.venv\Scripts\python.exe -m navguard ask "Show open incidents"
.\.venv\Scripts\python.exe -m navguard trace-nav 900001 --date 2026-11-28
.\.venv\Scripts\python.exe -m navguard evaluate --provider local
```

[Validation evidence](docs/validation.json) records actual tests and skips.
[Rule coverage](docs/rule-coverage.md) is generated from test outcomes.
[Assistant evaluation](docs/eval-report.md) includes failures.

The latest Windows run passed all 75 tests, including native DuckDB checks.
The earlier fresh 100-capture SQLite fixture rebuilt all 15 tables with matching content and
passed all 48 local assistant development cases. The original five wording
failures were fixed with bounded intent routing; this is a development
regression result, not unseen-question accuracy. See
[local assistant routing](docs/local-assistant-routing.md) for supported
wording, refusal checks and the nonempty test fixtures.

All 15 model queries also execute directly on native DuckDB hand fixtures,
with matching column names/types. Seven singular SQL controls and seven native
behavior checks pass, including an injected join duplicate and incident
verification on both engines. [Native SQL evidence](docs/native-model-verification.json)
records source hashes and distinguishes these component checks from the
remaining dbt lifecycle, snapshot and Athena acceptance.

## Milestones and GitHub

The original Windows foundation is Git commit `164c021`. Later checkpoints
are immutable source archives in `.milestones/`, with reviewable hashes under
[milestones/](milestones/). Writes to the original Windows `.git` were blocked.
The recovery checkout starts a new Git history from the hash-verified M14
archive and subsequent work. Its Git bundle preserves that new history; it
does not recreate the original commit objects or retrospective dates.

The remote has not been configured and nothing has been published. Follow
[the publication checklist](docs/github-publishing.md) when ready. Keep
`.milestones/`, data, exports, databases, credentials and the supplied Word
document out of Git. A synthetic-only Pages workflow is provided.

## Read next

| Document | Purpose |
|---|---|
| [Progress](docs/PROGRESS.md) | Implementation milestones and evidence gates |
| [Architecture](docs/architecture.md) | Local and AWS execution, boundaries and lineage |
| [BRD](docs/brd.md) | Users, questions, scope and acceptance criteria |
| [Runbook](docs/runbook.md) | Capture, repair, replay and incident handling |
| [Deployment](docs/deployment.md) | Account setup, region, IAM and SAM commands |
| [Data dictionary](docs/data-dictionary.md) | Grain, metric formulas and eligibility |
| [Evidence ledger](docs/evidence-ledger.md) | Claims that may and may not go on the resume |
| [Cost report](docs/cost-report.md) | Provisional estimates and measured-cost slots |
| [AWS continuity](docs/aws-continuity.md) | Export, parity and account expiry checklist |
| [Demo script](docs/demo-script.md) | Three-minute walkthrough and recording plan |

The private AWS stack reached `CREATE_COMPLETE` in ap-south-1 with live capture
disabled; see [deployment](docs/deployment.md) for the actual scope. Post-deploy
health checks, DuckDB/Athena parity, Gemini accuracy, Power BI Desktop review,
stranger testing, real incidents and 60-day live history remain separate gates.

**For information only; not investment advice. Excludes taxes, exit loads and benchmarks.**

Code and fictional fixtures: MIT. Source data rights remain with their owners.
