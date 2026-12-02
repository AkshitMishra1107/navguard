# NAVGuard implementation guide

**Prepared for Akshit Mishra · 2 December 2026, IST**

This handover explains what NAVGuard does, how its parts fit together, and what the recorded work proves. It describes source revision `76df40e` and the dated receipts linked below.

## 1. The problem and the main ideas

NAVGuard is a data governance platform for Indian mutual fund **net asset values (NAVs)**: the reported value per unit of a scheme on a valuation date. Its purpose is to make data reliability visible before someone calculates performance or compares funds.

A number can look reasonable while being duplicated, stale, incorrectly parsed, or superseded by a correction. NAVGuard keeps the original evidence, checks it, explains exclusions, tracks recovery, and attaches quality information to analytics. The public demonstration uses fictional funds and values; it is informational and excludes taxes, exit loads and benchmarks. See the [business requirements](brd.md) and [data-use boundary](../DATA_NOTICE.md).

Several terms recur throughout the code:

- **Capture:** one downloaded file plus metadata identifying when and how it arrived.
- **Contract:** a versioned description of acceptable layouts, fields and change handling.
- **Quarantine:** retaining a rejected line or invalid observation with its reason, rather than silently losing it.
- **Grain:** what one row represents. A NAV fact identifies a scheme, valuation date and capture; a later capture can correct the same date.
- **Mart:** a prepared table for a particular reporting question.
- **Trust and coverage:** how the measured controls performed, and how much evidence was available. Neither proves investment quality.
- **Snapshot/SCD history:** successive versions of changing scheme attributes, with validity periods.

Capture time answers “when did we receive this?”; valuation date answers “which day does the NAV describe?” They remain separate. A `run_id` links the capture, observations, controls, reconciliations and incident events. The [data dictionary](data-dictionary.md) defines the tables and metric conventions.

## 2. Architecture and where to read

```mermaid
flowchart TD
    A[Official source: private permitted use] --> B[Capture bytes and checksum]
    C[Fictional local fixtures] --> B
    B --> D[Immutable raw file and metadata]
    D --> E[Parser and contract checks]
    E --> F[Observations and quarantine]
    F --> G[Controls, reconciliation, incidents]
    G --> H[DuckDB operational warehouse]
    H --> I[Analytics and local dbt]
    H --> J[Private partitioned Parquet]
    J --> K[Athena dbt]
    I --> L[Governed marts]
    K --> L
    L --> M[Catalog, Power BI, guarded assistant]
    G --> N[Optional issue and alert integration]
```

Python owns the operational evidence. dbt transforms that evidence into documented SQL models; it does not replace capture or incident processing. DuckDB is suitable for this bounded batch workload and portable local setup. SQLite provides a dependency-light fallback, but cannot establish native DuckDB, dbt or Athena execution. The [architecture](architecture.md) explains these boundaries.

| Responsibility | Concrete entry points |
|---|---|
| Commands, configuration and fictional fixtures | [cli.py](../src/navguard/cli.py), [config.py](../src/navguard/config.py), [demo.py](../src/navguard/demo.py) |
| Capture, parsing, orchestration and references | [capture.py](../src/navguard/capture.py), [parser.py](../src/navguard/parser.py), [pipeline.py](../src/navguard/pipeline.py), [backfill.py](../src/navguard/backfill.py) |
| Contract and control registry | [amfi_nav_daily.yml](../contracts/amfi_nav_daily.yml), [rules.yml](../rulebook/rules.yml), [thresholds.yml](../rulebook/thresholds.yml), [quality.py](../src/navguard/quality.py) |
| Persistence, recovery and explanations | [warehouse.py](../src/navguard/warehouse.py), [transfer.py](../src/navguard/transfer.py), [lineage.py](../src/navguard/lineage.py), [incidents.py](../src/navguard/incidents.py) |
| Metrics, assistant and presentation | [analytics.py](../src/navguard/analytics.py), [assistant.py](../src/navguard/assistant.py), [evaluation.py](../src/navguard/evaluation.py), [catalog.py](../src/navguard/catalog.py), [Power BI generator](../scripts/build_powerbi.py) |
| SQL, cloud and automation | [dbt project](../dbt/dbt_project.yml), [SAM template](../infra/template.yaml), [capture Lambda](../ingestion/lambda_handler.py), [cloud processing](../scripts/process_cloud.py), [workflows](../.github/workflows) |

## 3. From source bytes to governed data

The capture layer writes bytes using exclusive file creation, then records SHA-256, byte and line counts, HTTP status, source kind, timestamps and a unique run identifier. Processing recalculates the checksum before loading. This supports evidence preservation and reproducibility; a checksum verifies byte identity, not the correctness of an upstream NAV.

The stateful parser understands the registered six-column legacy and eight-column extended layouts. Category and fund-house headings give context to subsequent scheme rows; fund-house context resets at a category boundary. It retains original strings alongside parsed dates, decimal NAVs and separately inferred plan/option classifications. Unknown headers and malformed lines have explicit outcomes. Nonblank-line accounting includes headers, headings, parsed rows and structural rejects.

Parseable but invalid values remain in observations with `typed_valid=0`; structurally unparseable lines remain in `rejected_rows`. Duplicate source lines stay inspectable while only one accepted factual grain contributes downstream. Transaction rollback prevents partial capture transformations from becoming successful evidence.

Replay processes retained metadata chronologically and verifies raw hashes. Reprocessing an existing run is idempotent: it does not create duplicate operational results. A rebuild should target a fresh database. Historical requests split into inclusive windows of at most 90 days. Reference imports validate the complete input before mutation, reject duplicate keys, and affect subsequent captures rather than rewriting previous control results. See [source mapping](source-to-target.md) and the [runbook](runbook.md).

The per-NAV audit command joins capture fingerprints, original values, quality outcomes, publication decisions and revisions. A timezone-aware historical cutoff includes only captures whose processing had completed by that time. The [recorded correction demonstration](nav-audit-trail.md) shows original NAV 100, valid correction 101, and an invalid later -10: accepted history stays 101 while the earlier view still exposes 100. The trace displays recorded hashes; replay performs the integrity check.

## 4. Quality, reconciliation and incident recovery

The registry defines **42 controls across six dimensions**. Structural rule prefixes are additional groupings within those dimensions, not a seventh dimension.

| Dimension | Examples | Weight |
|---|---|---:|
| Completeness | Required fields, heading context, unexpected volume or disappearance | 20% |
| Validity | Registered header, numeric/date validity, identifiers and allowed labels | 20% |
| Uniqueness | Duplicate scheme/date records and conflicting identifiers | 15% |
| Timeliness | Capture freshness, valuation age and delayed processing | 15% |
| Consistency | Classification agreement and metadata transitions | 15% |
| Accuracy | Reference agreement, revisions and peer anomaly checks | 15% |

Each result is `pass`, `fail` or `skipped`. Missing reference evidence stays skipped. Trust averages passed/applicable fractions using measured dimension weights; coverage accompanies it. High starts at 95 and Medium at 80. A critical failure suppresses publication. Window trust includes bad/quarantined observations, preventing exclusion of bad NAVs from artificially improving confidence. Thresholds remain provisional; see the [trust decision](decisions/0002-trust.md).

Three reconciliations answer different questions: source-to-staging accounts for every nonblank line; staging-to-core compares accepted unique grains by category/fund house; cross-source compares overlapping scheme/date keys with imported historical references. AMFI-to-AMFI agreement is consistency evidence, not independent validation. An absent comparison is not a pass.

Incidents deduplicate by rule and affected scope. Repeated failures increment occurrences, and a closed incident can reopen. Recovery requires **three consecutive measured passes**; skipped checks reset the streak. Stewards can record root cause, accept an exception, and revoke it, with audited events. Optional GitHub synchronization publishes control metadata without raw values. Its default is a dry run; `--apply` writes issues. Synthetic [incident drills](incidents/drill-01.md) demonstrate behavior without establishing real upstream incidents.

## 5. SQL modeling, analytics and reporting

The dbt project contains **15 models**: one staging model; four dimensions for scheme, date, category and fund house; two NAV fact models for snapshots and revisions; and eight marts covering trust, scorecards, source changes, incidents, returns, risk, leaderboards and Direct/Regular gaps. [Schema contracts](../dbt/models/schema.yml) specify model columns/types. Relationship and singular SQL tests detect invalid relationships, reconciliation breaks, join fanout and untrusted rankings. One [scheme-history snapshot](../dbt/snapshots/dim_scheme_history.sql) retains changing attributes.

The [local acceptance receipt](local-acceptance.json) records real dbt builds, **35 data tests**, repeat-build content checks across all models, unchanged and changed snapshot behavior, and logical-content restoration of all **15 operational tables** from CSV, JSONL and Parquet. These 15 operational tables are distinct from the 15 dbt models. Partitioned exports also reconcile. A [fresh-release Windows reproduction](clean-reproduction.json) passed all 15 acceptance checks; that was automated reproduction, with independent human review still pending.

Analytics calculate period returns, CAGR beyond a year, annualized sample volatility, drawdown and rolling-year statistics. Current rankings require eligible open-ended Growth plans, sufficient history and trust. Distribution options are excluded from NAV-based performance. Direct/Regular comparisons require matching date fingerprints and endpoints. A short prior-date tolerance handles weekends/holidays; excessive gaps invalidate relevant metrics. The 100-day demo does not invent unavailable 365/1095-day horizons.

The static catalog has seven views: overview, source health, fund explorer, category leaderboard, incidents/controls, data catalog and steward assistant. Its public fixture contains fictional values. Live-mode publication strips NAV histories, fund analytics and raw incident values, while aggregate publication still requires rights review. [UI evidence](ui-verification.json) records desktop interactions, all seven mobile routes at 390 pixels and four routes at 320 pixels.

The generated [Power BI project](../dashboard/README.md) embeds fictional Power Query tables. Native Desktop verification covered five populated pages, relationship/data refresh, a fund slicer filtering two visuals, a PBIX and a five-page PDF. Fixes included a case-insensitive `nav`/`NAV` naming collision and PBIR version compatibility. A separate official Athena ODBC test imported **one constant-query row** into Source health. That proves connectivity, not a full dashboard refresh from all Athena marts.

## 6. The guarded assistant and its actual results

The local provider uses reviewed queries, bounded intent routing and governance lookup. The optional private Gemini provider generates a structured answer/SQL proposal. Governance retrieval reads an allowlist of repository files. SQL executes against an isolated SQLite snapshot containing only referenced approved marts. Engine authorization denies writes, hidden tables, external functions and recursive queries; output is capped at 100 rows and execution at three seconds. Questions, SQL, outcomes and row counts are audited. The public browser helper performs catalog lookup and contains no provider key.

The [evaluation report](eval-report.md) distinguishes two results:

- **Local: 48/48** fixed fictional development cases. Earlier failures informed routing fixes; this is regression evidence, not unseen-question accuracy.
- **Gemini 3.5 Flash-Lite: 79/144**, covering the same 48 cases with three prompts: plain 22/48, schema 25/48, examples 32/48. Failures include citation/mode errors, rejected SQL and wrong result sets.

These scores measure the combined assistant and guardrails. Some refusals occur before a provider call, and empty-result equivalence weakens some SQL cases. [Published case scores](../assistant/eval/published/gemini.csv) support inspection; private raw provider responses are not published.

## 7. Cloud, measured evidence and delivery history

SAM provisions private encrypted/versioned S3, Lambda, schedules, Glue metadata, Athena and monitoring. Lambda captures bytes; scheduled GitHub processing transforms them and persists private warehouse state in S3. Serialized state updates and versioning support recovery. The heartbeat advances only after complete processing/parity. Live collection remains disabled.

The [AWS receipt](aws-verification.json) records **19 passed checks** on a 36-resource stack in Mumbai, including private bucket protections, disabled capture/schedules, Lambda health, budget configuration and Athena connectivity. A **separate disposable validation stack** established [DuckDB–Athena parity](athena-parity.json): both adapters built 15 models and one snapshot, passed 35 tests, and matched every model's row count plus exact summed NAV on 100 fictional captures. The validation stack was deleted. This is bounded parity evidence, not complete cell-by-cell equivalence or unattended reliability.

Keep the other measurements separate:

| Receipt | Observed scope |
|---|---|
| [Real-source check](real-source-verification.json) | One official AMFI response: 14,464 parsed rows, 22 quarantined lines, complete accounting; response retained only in memory, no real NAV publication |
| [Benchmark](benchmark.json) | 50,000 fictional schemes, 1,300,016 control results, 104.935 seconds on the recorded Windows machine; idempotent replay verified |
| [Historical validation](validation.json) | 86 tests, no failures/errors/skips, all 42 rules exercised; recorded on 30 November 2026 IST, rather than a freshly executed count for the current revision |

The benchmark is a single-machine persistence workload, not distributed throughput. Compatibility with one real response does not establish source accuracy, permission, or historical coverage. Current test totals and coverage must come from the actual revision's CI output; this guide makes no new pass-count claim.

The [milestone index](milestones.md) preserves progression: core capture/governance and local handover; private assistant/cloud work; demo/Power BI recovery; portable audit lineage; installed native engine/model checks; and the M23 portfolio release. Manifests preserve source checkpoint hashes, not invented backdated commits. The [portable Git bundle receipt](git-bundle-verification.json) preserves actual recovery history. The recorded three-minute video and nine-page review are [rendered CLI presentation assets](media/build-status.json), separate from native UI verification.

[CI](ci-cd.md) runs Python 3.12/3.13 on Linux/Windows, a 75% coverage floor, lint, generated-metadata drift, full dbt/recovery acceptance, publication checks and infrastructure validation. Actions use full commit pins. Pages/deployment consume a successful main-push check for the same commit; AWS uses OIDC and a production environment. Repository settings and current hosted status require direct observation; workflow source alone does not prove enforcement.

Older [project-overview](project-overview.md), [progress](PROGRESS.md), M19/M22 and test-plan notes accurately describe earlier blockers. Their pending dbt/Athena, Gemini, AWS and native UI items were subsequently completed by the receipts above. The [release status](release-status.json) still correctly leaves live evidence open.

## 8. Run and verify it yourself

Run from the checkout root with Python 3.12 or 3.13. PowerShell commands:

```powershell
python -m venv .venv-release
.\.venv-release\Scripts\python.exe -m pip install -c requirements/constraints.txt -e ".[dev,dbt]"
.\.venv-release\Scripts\python.exe -m pip check
.\.venv-release\Scripts\python.exe -m navguard --backend duckdb demo
.\.venv-release\Scripts\python.exe -m navguard serve
```

Open `http://127.0.0.1:8000`. The demo creates 100 fictional captures, 12 schemes and three injected faults. It refuses to overwrite a populated warehouse; choose a fresh `--data-dir` when needed. Stop the server with Ctrl+C before running the next commands in the same terminal. On Linux/macOS use `.venv-release/bin/python`.

```powershell
.\.venv-release\Scripts\python.exe -m navguard status
.\.venv-release\Scripts\python.exe -m navguard evidence
.\.venv-release\Scripts\python.exe -m navguard incident list
.\.venv-release\Scripts\python.exe -m navguard ask "What does R-ACC-01 check?"
.\.venv-release\Scripts\python.exe scripts/verify.py --output-dir artifacts/verification
.\.venv-release\Scripts\python.exe scripts/acceptance.py --report artifacts/local-acceptance.json --artifacts artifacts/dbt
.\.venv-release\Scripts\python.exe scripts/check_repository.py --site site/public
.\.venv-release\Scripts\python.exe scripts/benchmark.py --sizes 1000 --report artifacts/benchmark.json
```

The last command is a quick benchmark; omit `--sizes 1000` for all recorded size tiers. Fresh receipt destinations preserve historical evidence. Acceptance runs an isolated synthetic fixture without AWS/provider calls. See [recovery](recovery.md) for export/restore and [NAV audit instructions](nav-audit-trail.md) for the independent correction scenario.

For the complete Windows toolchain use ` .\scripts\complete.ps1 -InstallOnly`, then ` .\scripts\complete.ps1 -VerifyOnly`. SAM uses a separate `.venv-deploy` because its Click requirement conflicts with stable dbt. Cloud credentials and optional Gemini configuration belong in private local configuration, never source or public artifacts.

## 9. Remaining work and how to explain the project

Persistent live operation still needs appropriate source permission, a source-update profile, actual elapsed operating history, reviewed real incidents, independent anomaly labels/review and independent reproduction. The evidence ledger establishes zero live operating days; 100 synthetic captures are not 100 operating days. Freshness/outlier thresholds need observed tuning.

[Project spend remains unmeasured](cost-report.md). The USD 5 monthly budget is an alert threshold, not a cap or verified monthly cost. Validation reported 541,761 scanned bytes across 158 queries; those are scan statistics, not a bill. Cost tagging was activated, but useful attribution needs later usage/billing refresh. Larger files require memory measurements before increasing the current bounded workload.

For an interview, walk through one story: open the fictional catalog; inspect an injected fault and its quarantine; explain its control and deduplicated incident; show why a ranking becomes ineligible; run the correction audit; then point to recovery and dbt/Athena receipts. Explain the original problem, your evidence and the remaining limit at each step. Do not describe the assistant as a trading adviser or the cloud stack as an established production service.

Resume-safe examples:

- Built a Python/SQL NAV governance pipeline with immutable replay, 42 documented controls, correction lineage, incident verification and trust-aware analytics across 15 dbt models.
- Validated DuckDB/Athena builds with 35 tests per adapter and matching model counts/aggregate NAV on a shared fictional fixture; verified content-matching restoration of 15 operational tables.
- Benchmarked a 50,000-scheme synthetic batch producing 1.3 million control results, and verified a five-page Power BI report with a separate one-row Athena connectivity probe.
