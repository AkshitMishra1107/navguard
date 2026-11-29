# NAVGuard: purpose and current state

NAVGuard is a governed data platform for Indian mutual fund net asset values.
It makes the reliability and limitations of source data visible before that
data is used for returns, risk measures or fund comparisons.

For example, a duplicate row, late valuation date or revised NAV can distort a
comparison. NAVGuard retains the source, checks its quality, records the
problem, and explains which observations can contribute to analytics.

The implementation captures immutable bytes and provenance; parses known AMFI
layouts; retains accepted and rejected rows; runs 42 controls across six quality
dimensions; calculates weighted trust with separate evidence coverage;
reconciles layers; tracks corrections and scheme changes; and manages incident
recovery. Analytics include Growth-plan returns, risk, eligible rankings and
aligned Direct/Regular comparisons. The local assistant explains controls and
queries approved marts through a restricted read-only snapshot.

The new NAV audit trail connects those components. A user can inspect one
scheme/date, review its source fingerprints and quality outcomes, and query a
historical cutoff. Its recorded correction demo retains 101 after a later
invalid -10 update, while the earlier view still returns the original 100.

The project includes a seven-view browser catalog, five-page Power BI source,
15 dbt models, AWS infrastructure, GitHub workflows, technical documentation,
a three-minute narrated command walkthrough and a nine-page review PDF.

## What has actually run

- A fresh SQLite run processed 100 synthetic captures for 12 fictional schemes.
- All 42 quality rules have fixture evidence.
- JSONL export and fresh-database rebuild matched all 15 tables by row count
  and logical content, including duplicates and nulls.
- The local assistant now passes all 48 fixed development cases after fixing
  five wording failures. Additional nonempty-fixture tests cover paraphrases,
  conflicting filters and refusals; this is not unseen-question accuracy.
- Power BI source generation produced five pages; a native-discovered NAV/nav
  name collision was fixed and regression-tested.
- The private AWS stack reached CREATE_COMPLETE in Mumbai with 36 resources.
  Three service checks were recorded; live capture remains disabled.
- A three-minute Windows-narrated video and a nine-page rendered review PDF
  were generated and checked. They are recorded-command presentation assets.
- Polly confirmed Kajal's neural voice and generated one of nine audio clips.
- A Google-only isolated Gemini readiness request passed on gemini-3.8-flash.
- M1 through M14 preserve the earlier progress; M15 records this recovery,
  portable verification and the new audit feature.
- M16 returns the new source to the original Windows project. Its local run
  passed 57 tests with one DuckDB skip and successfully rebuilt the catalog.
- M18 preserves the current public source in a verified portable Git history.
- M19 passes 70 tests with one missing-DuckDB skip and repeats the fresh
  100-capture, 15-table rebuild, five-page source and local 48-case evaluation.
- M20 supplies the complete install-only command. The user completed it;
  installed distributions and `pip check` are now verified.
- M21 fixes native DuckDB audit-column quoting and deterministic Windows
  metadata generation. All 74 tests pass, including native Parquet restoration.
  YAML lint and CloudFormation lint pass.
- M22 passes 75 tests with no skips. All 15 model SQL queries execute on
  native DuckDB hand fixtures with matching column names/types; seven singular
  SQL controls and seven native behavior checks pass. This does not establish
  full dbt runner, snapshot or Athena execution.

The synthetic captures are test fixtures, not 100 live operating days.
The SQLite results do not establish DuckDB/dbt execution or Athena parity.
Separate native DuckDB tests now pass; the full dbt run has not completed.

## Remaining acceptance

Native Power BI refresh/export and browser visual checks remain unverified.
The toolchain is installed. Full dbt execution, SQL lint and remaining
release/service checks still need completion.
Gemini readiness generation passed; its three-prompt evaluation remains incomplete. Polly's
remaining eight clips and the rest of the AWS service checks remain pending.
Approved real-source collection, unattended operating history, reviewed real
incidents and independent reproduction require actual observations.

Windows file and command access is restored. The desktop-control client still
reports an unavailable native pipe. Official PyPI HTTPS is reachable through
the configured proxy. Package installation was completed by the user, but
automatic approval review still stops the broader release/local acceptance
commands over unrelated Visual Studio telemetry with an unknown payload.
GitHub publishing is deferred as requested; no live production claim is made.
