# Daily Treasury operations

NAVGuard has two separately identified source modes. The mutual-fund catalog
uses fictional NAV fixtures. The operational feed uses real **U.S. Treasury
SLGS demand-deposit rates**. Treasury rates are never substituted for NAVs,
fund returns, rankings, or AMFI evidence.

## Automatic operation

The [operations page](https://akshitmishra1107.github.io/navguard/operations/)
shows the source's date, annualized effective rate, daily factor, retrieval
time, quality checks, response hashes, correction counts, and workflow link.
The website builds on GitHub's servers; the owner's laptop can be off.

`Publish catalog and daily Treasury data` runs at **22:17 UTC every day
(03:47 IST the following morning)** and after a successful main-push CI run.
A manual `workflow_dispatch` is also available. GitHub may delay scheduled
runs and can disable schedules after prolonged public-repository inactivity;
this is a portfolio workload, not a guaranteed production SLA.

Each run checks that its exact main commit passed Quality gates, fetches the
previous public report, retrieves the latest 90 calendar days from Treasury,
validates the responses and rows, builds the catalog and operations page,
scans the public outputs, and deploys through GitHub Pages. Initial publication
establishes the correction baseline. Later runs compare overlapping dates;
dates that simply age out of the rolling window are not counted as removals.

The source API needs no token. API pagination and response sizes are bounded;
the pipeline rejects inconsistent page totals, invalid dates/numbers,
conflicting duplicate dates, missing required fields, and data more than seven
calendar days old. Raw response bytes and their SHA-256 hashes are retained
in the workflow's `treasury-capture-*` artifact for **30 days**. These artifacts
are finite-retention evidence, not a permanent data archive.

The latest verified data and sanitized capture receipt are published as
`operations/data.json` and `operations/receipt.json`. Local filesystem paths
are omitted from the public receipt. The default public catalog still uses
fictional NAVs; only the separate operations page publishes Treasury rates.

## Failure handling

Failed extraction or validation prevents publication, preserving the previous
verified site. The page calculates capture age in the visitor's browser;
an old receipt cannot keep displaying a current status indefinitely.

An independent workflow, `Monitor Treasury freshness`, runs at **08:47 UTC
(14:17 IST)**. It checks the published receipt against a 36-hour capture SLA
and a seven-calendar-day source SLA. It raises a GitHub issue if the pipeline
missed its run or the source is stale. Pipeline failures also maintain the
same issue and assign it to the repository owner. A successful publication
closes the issue. GitHub email and push delivery depend on the owner's
notification settings; the repository issue itself is the automated alert.

Both schedules are hosted by GitHub, so they share GitHub availability limits.
Long-term uptime is measured only after the jobs actually run over time.
Never label a manual first run as unattended operating history.

## Reproduce and inspect

```powershell
python scripts/treasury_pipeline.py
python scripts/build_operations.py --output .work/treasury-preview
python -m http.server 4173 --directory .work/treasury-preview
```

Use `--help` for the permitted date-window and output options. Raw captures
default to ignored `data/treasury/`; normalized reports and receipts default
to ignored `artifacts/treasury/`. Python writes exact decimal strings, avoiding
binary floating-point rounding of source rates. A fresh capture records
source timestamps as observations; synthetic dates are never generated for it.

The transformation lives in `src/navguard/treasury.py`, the publication layer
in `src/navguard/treasury_site.py`, and the entry point in
`scripts/treasury_pipeline.py`. Offline tests exercise pagination, validation,
corrections, failure receipts, page publication and staleness. CI also runs the
browser-status logic with Node. The live source is contacted by the publication
job, not by pull-request tests.

## Source rights and meaning

Treasury describes Fiscal Data content as available for copying, adapting and
redistribution, including commercial and non-commercial use. This is an
official government rate feed, distinct from a commercial market quote or
mutual-fund NAV. A valid capture confirms the source contract and freshness;
it does not independently verify Treasury's economic calculations.

Primary sources: [Treasury dataset](https://fiscaldata.treasury.gov/datasets/slgs-daily-rate-table/),
[API documentation](https://fiscaldata.treasury.gov/api-documentation/),
[reuse terms](https://fiscaldata.treasury.gov/about-us/).

## AMFI remains separately controlled

AMFI daily archival capture still requires its written permission. The user
confirmed on **4 December 2026** that permission has not been received.
`NAVGUARD_LIVE_ENABLED` therefore remains disabled. The Treasury pipeline
does not grant AMFI permissions or establish AMFI operating history.

Before a future authorized AMFI run, `scripts/check_live_configuration.py`
requires the acknowledgement, private permission evidence's SHA-256 hash,
timezone-aware future permission expiry, distinct bucket names, runtime role,
and alert topic. The checker does not inspect the document or grant rights;
it verifies explicitly supplied metadata without printing private values.
The Lambda also checks permission metadata and expiry before contacting the
source. These controls fail closed when evidence expires.
