# Portfolio engineering review

Reviewed 29 November 2026. The intended role is data engineering with a governance and analytics focus.

Current [Amazon data engineer requirements](https://www.amazon.jobs/en/jobs/10605597/data-engineer-amazon-operations-finance-standardisation-and-automation) emphasize SQL, data modeling, warehousing and ETL. The [AWS data engineer exam guide](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/certification/approved/pdfs/docs-data-engineer-associate/AWS-Certified-Data-Engineer-Associate_Exam-Guide.pdf) covers orchestration and delivery. These are examples of relevant expectations, not guarantees of hiring.

| Original gap | Improvement and evidence |
|---|---|
| Small synthetic-only demonstration | Official AMFI response compatibility check: 14,464 rows parsed, 22 quarantined, full line accounting. Raw response is not retained or redistributed. |
| No measured persistence scale | Full 50,000-scheme synthetic capture: 1,300,016 quality results in about 105 seconds on the recorded machine; replay verified idempotent. |
| Native SQL components without dbt lifecycle | Real dbt build/docs, all 15 model content comparisons on repeat build, unchanged snapshot and changed SCD history. |
| Recovery checked by counts alone | All 15 operational tables restored from CSV, JSONL and Parquet with logical content digests; partitioned row reconciliation. |
| Slow native parameter binding | Profile showed repeated optional Python imports. DuckDB now ingests one strictly cast JSON payload per batch; inserts are atomic, preserve nulls/Unicode, and respect caller rollback. |
| Stale public assets could survive rebuilds | Generated output is staged and replaced; unrelated directories and the warehouse are protected; public docs use an allowlist; stale dbt artifacts are excluded. |
| Independent ungated deployment workflow | CI gate, platform/Python matrix, SHA pins, OIDC, same-commit delivery and environment boundary. Account settings and green hosted runs require actual publication. |
| Contradictory project entry points | Concise README, reproducible acceptance command, actual receipts, contribution/security guidance and verified milestone index. |

## Choices to explain in an interview

DuckDB fits a bounded daily batch and portable portfolio runtime. Spark or Kafka would add operating cost without solving the current workload. S3/SAM provide an optional replaceable cloud runtime. Actual benchmarks establish this design's present limit; they do not demonstrate distributed or million-row throughput.

The pipeline retains original captures and corrections instead of silently replacing a NAV. Publication depends on measured controls, and missing independent references reduce evidence coverage. Analytics eligibility is separate from the appearance of a numeric return.

Natural source keys identify schemes; fact grain includes scheme, valuation date and capture. The warehouse retains revisions; snapshots retain changing classifications. The dbt tests explicitly check join fanout and source/core reconciliation.

## Remaining evidence

Production acceptance still requires real unattended operating history, independent incident review, Athena parity, measured cloud cost, the full Gemini evaluation and an independent reproduction. The public demonstration uses fictional data under the source's data-use restrictions. Native Power BI refresh and export are recorded in [UI verification](ui-verification.json).
