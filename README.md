# NAVGuard

A data governance platform for Indian mutual fund NAVs. NAVGuard captures source bytes, validates a versioned contract, reconciles warehouse layers, manages incidents, and attaches quality evidence to analytics.

Built with **Python · DuckDB · dbt · SQL · AWS SAM · GitHub Actions · Power BI**.

[![Quality gates](https://github.com/AkshitMishra1107/navguard/actions/workflows/ci.yml/badge.svg)](https://github.com/AkshitMishra1107/navguard/actions/workflows/ci.yml)
[![Security analysis](https://github.com/AkshitMishra1107/navguard/actions/workflows/security.yml/badge.svg)](https://github.com/AkshitMishra1107/navguard/actions/workflows/security.yml)

[Live catalog](https://akshitmishra1107.github.io/navguard/) · [Power BI downloads](https://github.com/AkshitMishra1107/navguard/releases/tag/v0.1.1) · [Saved milestones](https://github.com/AkshitMishra1107/navguard/releases/tag/v0.1.0)

Read [NAVGuard's implementation guide](docs/implementation-guide.md) for the data flow, source files, verified work, run commands, and interview walkthrough.

## Real daily source operations

The separate **[Treasury operations page](https://akshitmishra1107.github.io/navguard/operations/)** runs a daily capture and validation pipeline against the official U.S. Treasury SLGS demand-deposit rate API. It shows source freshness, exact rate history, response checksums, and correction tracking. GitHub Actions performs capture, checks and Pages deployment at 22:17 UTC daily; a separate freshness monitor raises an issue if a run is missed. [Operation and source documentation](docs/treasury-operations.md)

Treasury rates have their own schema and source attribution. The mutual-fund demo below remains fictional; AMFI archival capture awaits written source permission. The first successful deployment verifies a real run; unattended operating history accumulates only as future scheduled jobs actually execute.

## Application preview

![NAVGuard overview showing the trust score, 42 quality controls, and measured control history](docs/images/navguard-overview.jpg)

The published catalog uses **fictional demonstration data**. The overview connects the trust score to control coverage and capture history. A score of 100 applies to the measured controls in the displayed fixture; skipped evidence remains visible. [Open the catalog](https://akshitmishra1107.github.io/navguard/) · [Frontend review and capture notes](docs/frontend-review.md)

<details>
<summary>Fund explorer and phone layout</summary>

![NAVGuard fund explorer showing a fictional scheme, selected horizon, trust eligibility, and NAV history](docs/images/navguard-explorer.jpg)

Scheme and horizon controls update the analytics. Unavailable long horizons remain unmeasured rather than being extrapolated from the 100-capture fixture.

<img src="docs/images/navguard-mobile.jpg" alt="NAVGuard overview at a 390-pixel phone viewport with navigation, a fictional-data notice, and quality indicators" width="320">

Captured from the live catalog on 2 December 2026. The fixture's displayed valuation date is 28 November 2026. These images show application behavior; the [evidence ledger](docs/evidence-ledger.md) links the pipeline, cloud, and recovery verification separately.

</details>

## Why this project

A plausible NAV is not necessarily trustworthy. Source layouts change, observations are corrected, history is incomplete, and missing evidence must not count as a passing control. NAVGuard makes those decisions inspectable.

- Immutable captures, checksums, chronological replay and per-NAV correction trails.
- **42 controls** across six quality dimensions, quarantine and three reconciliations.
- Incident deduplication, steward review and closure after three measured passes.
- **15 dbt models**, schema contracts, relationship tests and SCD snapshot history.
- Trust-aware returns, volatility, drawdown, rankings and aligned plan comparisons.
- Seven-view static catalog, a five-page Power BI report and a guarded read-only assistant.

## Start locally

Use Python **3.12 or 3.13**. No AWS account or API key is needed.

```powershell
python -m venv .venv-release
.\.venv-release\Scripts\python.exe -m pip install -c requirements/constraints.txt -e ".[dev,dbt]"
.\.venv-release\Scripts\python.exe -m navguard --backend duckdb demo
.\.venv-release\Scripts\python.exe -m navguard serve
```

Open **http://127.0.0.1:8000**. On Linux/macOS use `.venv-release/bin/python`.

The demo builds 100 fictional daily captures, twelve fictional schemes and three injected faults. Incomplete 365/1095-day horizons remain unavailable. To preserve an existing database, use a new `--data-dir`; demo never overwrites a populated warehouse.

## Reproduce the evidence

```powershell
.\.venv-release\Scripts\python.exe scripts/verify.py
.\.venv-release\Scripts\python.exe scripts/acceptance.py
.\.venv-release\Scripts\python.exe scripts/benchmark.py
.\.venv-release\Scripts\python.exe scripts/check_repository.py --site site/public
```

The acceptance runner uses a fresh, isolated synthetic fixture. It executes dbt twice, checks model content, verifies unchanged and changed SCD history, restores all 15 operational tables from CSV/JSONL/Parquet, checks partitioned exports, evaluates the assistant, and rebuilds the catalog. Receipts are written only from observed results.

| Evidence | Observed result |
|---|---|
| [Local acceptance](docs/local-acceptance.json) | Native DuckDB, dbt lifecycle, recovery and catalog checks |
| [Load benchmark](docs/benchmark.json) | 50,000 schemes; 1,300,016 quality results; about 105 seconds on the recorded Windows run |
| [Real-source compatibility](docs/real-source-verification.json) | Official AMFI response: 14,464 parsed rows, 22 quarantined lines, complete accounting |
| [Rule/test evidence](docs/validation.json) | Actual test outcomes and all 42 rule checks |
| [Assistant evaluation](assistant/eval/published/local.json) | 48/48 development regression cases; these cases informed fixes |
| [Gemini benchmark](docs/eval-report.md) | 79/144 across three prompts on the fixed fictional development set |
| [DuckDB–Athena parity](docs/athena-parity.json) | Both adapters built 15 models and passed 35 tests with matching model counts and summed NAV |
| [Catalog and Power BI verification](docs/ui-verification.json) | Published catalog checked at 320 and 390 pixels; all five report pages refreshed in Power BI Desktop |
| [Clean-checkout reproduction](docs/clean-reproduction.json) | Fresh Windows clone and Python environment passed all 15 local acceptance checks |

The real-source check reads one official response in memory and retains a hash and compatibility counts. It does **not** archive or redistribute real NAVs. The larger benchmark is explicitly synthetic. See [data use](DATA_NOTICE.md).

## Delivery and operations

[CI/CD](docs/ci-cd.md) runs Python/platform matrices, a coverage floor, lint, generated-schema drift checks, full dbt/recovery acceptance, publication checks and SAM validation. Deployment and Pages consume a successful check of the **same commit**. Actions are pinned to verified commit hashes; AWS uses OIDC and a protected production environment.

SAM lives in a separate environment because its Click pin conflicts with stable dbt:

```powershell
.\scripts\complete.ps1 -InstallOnly
.\scripts\complete.ps1 -VerifyOnly
```

The private AWS stack passed 19 service checks with live capture disabled. A separate stack verified Athena parity and was deleted after collecting results. [Release status](docs/release-status.json) records the observed results and remaining live requirements.

## Explore the work

- [Architecture and boundaries](docs/architecture.md) · [Data dictionary](docs/data-dictionary.md) · [Runbook](docs/runbook.md)
- [Portfolio review and tradeoffs](docs/portfolio-review.md) · [Resume and interview notes](docs/resume.md)
- [Saved milestone provenance](docs/milestones.md) · [Contribution guide](CONTRIBUTING.md) · [Security](SECURITY.md)
- [Three-minute narrated demo, M12 recorded edition](output/video/NAVGuard_CLI_Demo.mp4) · [Demonstration review](output/pdf/NAVGuard_Demonstration_Review.pdf)
- [Power BI project](dashboard/NAVGuard.pbip) · [NAV audit trail](docs/nav-audit-trail.md)

Original checkpoint archives remain in ignored `.milestones/`; their verified manifests are included in source, and a checksummed checkpoint package ships with the release. The portable Git bundle preserves actual recovery history. Checkpoints are not fabricated commits or backdated development.

## Cleanup

`python scripts/cleanup.py` previews disposable build/cache files. Add `--apply` to remove them. It preserves private data, credentials, environments, milestones, source and final deliverables.

Code and fictional fixtures: MIT. Upstream data rights remain with their owners.

**For information only; not investment advice. Excludes taxes, exit loads and benchmarks.**
