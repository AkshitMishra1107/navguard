# Understanding NAVGuard and Checkout Compass

Recorded on 2 December 2026. Start here, then read each project's implementation guide. These projects demonstrate different parts of data work: NAVGuard checks whether data can be trusted; Checkout Compass uses event data to explain a customer journey and model a business opportunity.

| Project | Main question | Main tools | Detailed guide |
| --- | --- | --- | --- |
| NAVGuard | Can we trace, validate, reconcile, and explain each mutual fund NAV observation? | Python, DuckDB, dbt, AWS, Power BI | [NAVGuard implementation guide](implementation-guide.md) |
| Checkout Compass | Where do ecommerce sessions leave an ordered funnel, and what might checkout recovery be worth? | Python, SQL, DuckDB, BigQuery, JavaScript | [Checkout Compass implementation guide](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/blob/main/docs/implementation-guide.md) |

## What was delivered

### NAVGuard

NAVGuard has an executable local pipeline, a versioned data contract, immutable source captures, replay, quarantine, 42 documented quality controls, reconciliations, incident handling, analytics, and a public catalog. Its dbt project builds 15 models and one history snapshot. The project includes a five-page Power BI report, recovery/export tooling, a constrained assistant, infrastructure code, CI/CD, and evidence receipts.

The development work also completed native DuckDB and dbt acceptance, an isolated DuckDB–Athena parity run, 19 AWS service checks with capture disabled, native Power BI refresh/export, a one-row Athena ODBC connection probe, a fresh-checkout automated reproduction, and a measured Gemini evaluation. The guides explain the scope of each check. A connection probe establishes connectivity; it does not establish a full production reporting pipeline.

Saved milestone archives and manifests were retained. They preserve the actual checkpoints without inventing a sequence of historical Git commits. The public release includes a sanitized milestone package and checksum evidence.

[Repository](https://github.com/AkshitMishra1107/navguard) · [Live catalog](https://akshitmishra1107.github.io/navguard/) · [Power BI downloads](https://github.com/AkshitMishra1107/navguard/releases/tag/v0.1.1) · [Milestone release](https://github.com/AkshitMishra1107/navguard/releases/tag/v0.1.0)

### Checkout Compass

Checkout Compass has a bounded BigQuery extraction process, canonical CSV validation, a Python/DuckDB analysis package, SQL for an ordered session funnel, transaction deduplication, revenue coverage diagnostics, segment aggregation, and an interactive dashboard. The dashboard has channel/device filters, stage details, three recovery assumptions, responsive layouts, and a downloadable aggregate report.

The official analysis was extracted and executed. A separate fictional fixture provides a repeatable regression scenario. Ten Python tests, five JavaScript calculation tests, three browser tests, report reconciliation, packaging checks, protected-main delivery, and GitHub Pages deployment were verified for the v1.1.0 release.

[Repository](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis) · [Live dashboard](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/) · [Release v1.1.0](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/releases/tag/v1.1.0)

## Which data is real

| Evidence | Data used | What the result establishes |
| --- | --- | --- |
| NAVGuard public demonstration | Twelve fictional schemes and 100 generated daily captures with injected faults | Reproducible pipeline behavior, control handling, analytics, and UI behavior |
| NAVGuard large benchmark | 50,000 synthetic schemes; 1,300,016 quality results | Recorded single-machine performance, approximately 105 seconds on that Windows run |
| NAVGuard official-source check | One official AMFI response inspected in memory | Parser compatibility: 14,464 parsed rows and 22 quarantined lines, with complete accounting |
| NAVGuard Athena parity | The same fictional fixture on both adapters | Matching model row counts and summed NAV, with 35 dbt tests passing per adapter |
| Checkout Compass primary dashboard | Google's official obfuscated Merchandise Store GA4 sample | An observed funnel and reported purchase revenue within the sample's limitations |
| Checkout Compass scenario demo | 12,000 fictional sessions | Deterministic examples and regression expectations |

NAVGuard does not publish a live archive of AMFI NAV values. Its synthetic benchmark must be described as synthetic. Real-source permission, sustained live operation, independently reviewed real incidents, and actual attributed project spend remain separate requirements.

Checkout Compass profiles **4,295,584 source events** across 92 dates, from 1 November 2020 to 31 January 2021. Its model uses **822,743 relevant events** after the extraction's funnel selection, session handling, first-page-view selection, and deduplication. Source events, modeled events, sessions, and orders are different units. The source total is not the number of rows processed by the final DuckDB funnel.

## How to understand the results

### NAVGuard follows evidence from a source observation to a decision

Imagine a fictional capture containing a missing NAV. The pipeline retains the original capture and its checksum, parses the valid records, records the rejected or suspect record, and evaluates the applicable controls. Failed evidence can affect trust, create or update an incident, and change what the catalog displays. Replaying the retained capture makes that decision inspectable.

This example is an explanation of the designed workflow. The implementation guide links the actual parser, rules, incident logic, and tests. The central idea is that an attractive chart should have evidence behind every value and every quality claim.

### Checkout Compass follows an ordered path within a session

A session qualifies for purchase only after landing, product view, add to cart, and checkout occur in order. Counting every purchase event without enforcing that sequence would answer a different question. Missing tracking stages and tied timestamps can exclude genuine shopping activity from this strict funnel, so a recorded exit is not automatically proof that a shopper deliberately abandoned a purchase.

The official model reports **333,683 landing sessions**, **5,130 checkout sessions**, and **2,752 purchase sessions**. The checkout difference is **2,378 sessions**, or **46.4%** of checkout sessions. The model attributes **2,721 unique valued transactions** and **$195,658.00 in reported USD revenue** to the ordered funnel. Purchase sessions and transaction IDs need not have equal counts.

The 10% recovery calculation is:

```text
2,378 checkout exits × 10% = 237.8 expected recovered purchase sessions
237.8 × ($195,658 / 2,721 valued transactions) = $17,099.40
```

That dollar figure is a hypothetical scenario assuming one order per recovered session at the observed order average. It is not measured lost revenue or demonstrated revenue uplift. The displayed $71.91 order average is rounded for presentation; the calculation uses the underlying ratio before rounding the final amount.

## What testing and CI/CD mean here

**Unit and regression tests** check specific rules and calculations, including broken or incomplete input. **Acceptance tests** exercise a larger workflow and verify that its outputs agree. **Browser checks** operate actual pages at desktop and phone sizes. **CI** runs automated checks on GitHub for proposed changes. **CD** publishes the checked dashboard or catalog after the required main-branch checks pass.

Both repositories use pull requests, required checks, and controlled merges. The production workflow has additional gates; publishing documentation does not enable NAVGuard live source capture. Checks and receipts identify their revision and fixture, so a historical test count should not be treated as the current total for all later versions.

## A practical reading and demonstration order

1. Read the first three sections of each implementation guide: purpose, data, and architecture.
2. Open the published dashboard/catalog and use a filter or navigate to a fund. Explain what changed and where that value came from.
3. Follow one source file through the pipeline. For Checkout Compass, start with the export SQL and end with the aggregate JSON. For NAVGuard, start with capture/parser code and follow one control into its evidence and incident records.
4. Reproduce the local fictional fixture using the commands in the relevant guide. This does not require cloud billing or publishing real source data.
5. Read the limitations before practicing the interview walkthrough and resume bullets. Explain the reason for each design choice, including what the evidence does and does not prove.

## Vocabulary to learn

| Term | Meaning in these projects |
| --- | --- |
| Data contract | Required fields, types, and meanings expected from input data |
| Provenance | Information that lets you trace an output to its source and transformation |
| Checksum | A digest used to check that a file's bytes match a recorded version |
| Quarantine | Preserving problematic records separately so they can be inspected |
| Replay | Processing a retained capture again in a controlled order |
| Reconciliation | Comparing layers or totals to detect missing, duplicated, or changed data |
| dbt model | A SQL transformation managed as part of a dependency graph |
| Snapshot | A record of how selected data changes over time |
| Funnel | A sequence of customer actions counted under an explicit ordering rule |
| Coverage | How much eligible data contains the identifiers or values needed for a metric |
| Recovery scenario | An estimate calculated from an assumed improvement, rather than an observed outcome |

## Related portfolio and cleanup work

The GitHub profile features Checkout Compass, NAVGuard, xv6 Plus, and the YouTube AWS ETL project in that order. It includes a looping terminal-style ASCII dolphin with a still version for reduced-motion preferences. The SQL Dolphin Lab link, interactive lab, assets, and dependency were subsequently removed and the change was deployed.

Cleanup removed obsolete intermediate ecommerce extracts, older generated reports, temporary rendering/probe files, reproducible dependency caches, and the portable Google Cloud SDK used for extraction. Approximately 988 MB of explicitly identified temporary files were removed. Source repositories, the official private extract and receipt, private authentication configuration, saved milestones, final deliverables, and existing personal Power BI edits were retained. Six merged profile branches were removed and automatic merged-branch cleanup was enabled.

The separate request to delete `RnD_TaskSY_2025`, `test`, `Portfolio_new`, and `Portfolio` had not completed when this guide was written: the final browser deletion was blocked pending fresh confirmation. Those repositories are not part of either data project's implementation.
