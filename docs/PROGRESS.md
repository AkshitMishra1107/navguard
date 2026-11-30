# Progress and release gates

## Current portfolio release — 30 November 2026 IST

This section supersedes older pending statements below. Historical entries are retained as milestone provenance.

- Native 100-capture DuckDB fixture completed; real dbt build executes 15 models, 35 data tests and the snapshot. Repeat builds preserve content; changed and unchanged SCD history are verified.
- Complete local acceptance verifies all 15 operational tables restored from CSV/JSONL/Parquet, partitioned exports, the 48-case local development regression and the catalog. See `local-acceptance.json`.
- Official AMFI response inspected in memory: 14,464 rows parsed, 22 quarantined lines, complete accounting. No real NAV data retained. See `real-source-verification.json`.
- Synthetic 50,000-scheme full capture/control/history benchmark produced 1,300,016 quality results in approximately 105 seconds on the recorded machine. See `benchmark.json`.
- Bulk native insertion is atomic and respects caller rollback. A multi-date history regression, S3 state-error handling, last-good site recovery, and actual tracked-file publication checks were hardened after independent review.
- SHA-pinned CI, platform/Python matrices, same-commit delivery, CodeQL, OIDC environment subjects, reproducible constraints and separate SAM/dbt environments are configured. Hosted CI and repository protections are recorded only after actual GitHub verification.
- Desktop Brave interactions and published mobile navigation were verified. With the corrected PBIR metadata, Power BI Desktop loaded and refreshed all five pages, filtered the fund visuals and exported native PBIX and PDF artifacts. See `ui-verification.json`.
- All 19 saved checkpoint archives passed ZIP integrity checks; 18 matched their original manifests, and M15 has a newly recorded digest without an original matching manifest. No checkpoint dates were invented.
- Authorized elevated Git commands now work: branch `codex/portfolio-release` preserves original foundation `164c021`. The separate recovery Git bundle is retained as historical evidence.

- The refreshed AWS session verified all 19 infrastructure checks. Both adapters completed the same isolated dbt fixture with matching model counts and NAV totals. The validation stack was deleted.
- Gemini 3.5 Flash-Lite completed the 144-case evaluation across all three prompt variants. Results include failed cases and separate counts by variant.
- A fresh Windows clone of the public v0.2.0 tag passed all 15 acceptance checks. Power BI Desktop refreshed one table through the Athena ODBC driver in a separate disposable report.

Independent reproduction and authorized live operating history remain open. The default local release keeps fixture processing local and capture disabled.

## Historical implementation record

This file records implementation milestones. The initial Git commit and later
immutable source archives with checksum manifests preserve the checkpoints.
Synthetic demonstrations never count as operational evidence.

| Milestone | Scope | State |
|---|---|---|
| M1 | Repository, contract, 42-rule catalog, data notice | Complete; commit 164c021 |
| M2 | Immutable capture, stateful parser, local warehouse, replay | Implemented and tested on SQLite; M2-core source checkpoint saved |
| M3 | Quality controls, reconciliation, incidents, dbt models | 42 rule checks verified; dbt contracts/models prepared; engine execution pending dependencies |
| M4 | Analytics, catalog, guarded assistant and evaluation | Functional synthetic catalog; metric fixtures pass; local assistant 43/48; Gemini pending |
| M5 | AWS infrastructure, CI, documentation and release checks | SAM/OIDC/workflows and five-page PBIP prepared; local checks run; external acceptance pending |
| M6 | Hardened release runner, incident review, source faults, pair safeguards, SQL/report checks and private Gemini setup | Locally verified; source checkpoint M6-local-release; external access still required |
| M7 | Encrypted Windows credential store, terminal entry, Gemini model discovery, bounded retries and redirect protection | 43 tests passed, one DuckDB test skipped; external execution blocked by approval review |
| M8 | Credential-source inclusion in Git and source archives | Corrects the broad credential filename exclusion; private data remains excluded |
| M9 | Named AWS profile support and browser-login handoff | Completion script parses; external status records the explicit approval and repeat automatic-review rejection |
| M10 | Actual private AWS deployment, inline SAM packaging and non-capture health checks | CloudFormation CREATE_COMPLETE; 36 reviewed additions; live capture disabled; service verification pending cache refresh |
| M11 | Refreshed AWS authentication and recorded partial service verification | Stack complete, capture disabled and raw bucket public-access blocks verified; remaining checks interrupted by automatic review |
| M12 | Recorded CLI demonstration, review PDF, offline narration and logical-content rebuild checks | Nine recorded commands; all 15 tables rebuild identically; three-minute narrated video and nine-page reviewed PDF generated |
| M13 | Resumable AWS Polly narration, clip provenance checks and safe video replacement | Kajal neural voice confirmed; one clip generated; remaining clips blocked by automatic review; Power BI window visible but control approval timed out |
| M14 | Native-discovered Power BI model naming fix | Reproduced case-insensitive NAV/nav collision; renamed measure and chart binding to Selected NAV; regenerated project and regression check pass; corrected native opening remains pending |
| M15 | Portable recovery, Git bundle and per-NAV evidence trails | M14 source hash verified; 100 fresh synthetic captures and 15-table rebuild pass; correction/as-of audit feature tested; missing Linux dependencies and native/cloud gates remain explicit |
| M16 | Returned M15 to Windows and verified the full local path | 24 files synced with backups and no conflicts; 57 tests passed, one DuckDB skip; catalog, pipeline, rebuild and audit demo passed; proxy-aware installer validated but dependency installation stopped by automatic review |
| M17 | Guarded Gemini readiness and durable evaluation evidence | Real generation check passed on gemini-3.8-flash; 144-case evaluation interrupted by automatic review before a completed case result; per-case result/response checkpoints tested; local Power BI API could not authenticate |

Git writes became restricted after the initial foundation commit. The remaining
milestones are preserved as source archives under `.milestones/` and file/hash
manifests under `milestones/`. Nothing was pushed. Do not interpret a source
checkpoint as an AWS deployment or external acceptance result.

## Evidence that requires elapsed time or external access

Latest Windows verification (29 November 2026 IST): 61 tests executed, 60 passed and one
DuckDB integration test explicitly skipped. All 42 rule subtests passed; eight
source-file fault cases were also exercised. Ruff, JavaScript syntax, Python
compilation and PowerShell parsing passed. Interrupted implementation work has
been completed and tested. Source snapshots M2-core, M5-local-handover and
M6-local-release preserve progress without inventing Git commits. The new
credential tests exercise real Windows DPAPI round trips with dummy values;
HTTP tests simulate transient and authentication failures without network I/O.
The checkpoint test verifies that the credential-handling source module is
retained while encrypted keys and other private data are excluded. M8 fixes
the generic filename exclusion that omitted this new module from M7; use M8
as the source restore point for that fix. M9 adds the AWS authentication handoff.

The fresh release run also built 100 synthetic captures, round-tripped the CSV
export, generated the catalog and Power BI project, and reran the 48-question
local evaluation. `docs/release-status.json` records actual passed, blocked and
pending steps. These are not DuckDB/Athena or live-operating evidence.

The network update made PyPI and AWS reachable. The old default profile returned
`InvalidClientTokenId`. The new `navguard` browser-login profile passed STS and
enabled deployment in ap-south-1. CloudFormation accepted the inline canonical
Lambda template and completed the 36-resource stack. Capture and data-use
parameters remain false, and optional concurrency reservation was omitted for
the account's quota of 10. No AWS identifiers are reproduced in this report.
Gemini credentials are now stored with Windows user encryption and a stable
Flash model was discovered. Generation and evaluation remain unverified.

Automatic approval review stopped the dependency installer, graphical entry
window and Gemini generation check because it reported an unidentified Visual
Studio telemetry request with an unknown payload. Telemetry opt-out variables
did not prevent the installer rejection. No rejected command was repeated
unchanged. The replacement terminal credential store uses native Windows APIs
and makes no network requests; its save and decrypt checks passed. The external
checks were retried after the user explicitly approved the reported disclosure;
automatic approval review rejected both generation and package installation
again. No further unchanged retries are scheduled. A named AWS browser-login
profile is documented so that old default-profile keys do not override it.
The private stack is now deployed; GitHub remains unpublished. The combined
Python service verifier and a minimal isolated Gemini connectivity test also
encountered the same automatic-review rejection. A subsequent native AWS CLI
read failed because session credentials needed refresh and this environment
cannot write `.aws/login/cache`. Native and Python CLI verifiers are prepared;
post-deploy checks are not reported as passed before their actual completion.
The user's subsequent cache refresh succeeded. The native verifier completed
three checks: the 36-resource stack is complete, both capture parameters are
false, and the raw bucket's four public-access blocks are enabled. Automatic
approval review stopped the verifier again, so its report remains incomplete.
No further credentials or repeated login steps are requested for that block.

The offline presentation build now records nine actual CLI commands, including
a new JSONL export/rebuild. All 15 tables match by logical row content and row
count. The comparator has a regression test for columns appended by older
schema migrations; no restored data values were lost. The local assistant
evaluation was rerun and remains 43/48. The rendered, narrated CLI video is
exactly three minutes at 1280x720 with captions, an SRT and narration text. Its
matching nine-page PDF was rendered with Poppler and visually inspected. This
is a recorded-output presentation, not native browser or Power BI footage.
No new external retry was made to bypass the unresolved approval rejection.

At the user's request, Polly narration was added as a new integration. AWS
confirmed the neural Indian English voice Kajal and generated one 18.744-second
24 kHz MP3 for 302 characters. Automatic review stopped the script after that
first clip, reporting unrelated traffic to dc.services.visualstudio.com with
an unknown payload. The remaining clips were not retried. Video encoding now
rejects incomplete or changed Polly clips and checks a temporary output before
replacing the working Windows-narrated video. Regression checks cover partial,
stale, modified and unexpected-path audio manifests. The Power BI application
is now listed; its first control approval timed out. The next attempt reported
a minimized window, which the user was asked to restore before inspection.

The restored Power BI window exposed a real model error: its case-insensitive
name rules reject a `NAV` measure beside the `nav` column. The new regression
assertion failed on that model and passed after the measure and visual binding
were renamed `Selected NAV`. The generator also rejects future collisions.
The corrected five-page source has been regenerated. Subsequent native
inspection encountered a monitor-capture failure (0x80070057), so corrected
opening, refresh, PBIX saving and native PDF export remain unverified.

- Three-day update-time study and historical comparison: not collected.
- Seven consecutive live capture days: not collected.
- AWS stack creation: verified CREATE_COMPLETE with capture disabled.
- Post-deploy health/configuration checks: three verified; remainder blocked by automatic review.
- DuckDB/Athena data parity: not verified.
- Sixty consecutive unattended days: not collected.
- Three independently reviewed real incidents: not collected.
- Gemini structured readiness request: passed; full three-prompt evaluation interrupted before any completed case result.
- Power BI source project generated; native open/refresh/PDF validation pending.
- Rendered narrated CLI video and review PDF: generated and verified.
- Browser visual verification, native screen recording and independent stranger test: pending.
- GitHub publication: deferred at the user's request.

Do not fill resume placeholders until the evidence ledger supports them.

## Recovery verification

The source was recovered into a Linux workspace from the hash-verified M14
archive. A fresh fixture processed 100 synthetic captures, exercised the CLI,
rebuilt all 15 tables with matching content and generated five-page Power BI
source. The local assistant remains 43/48. The new NAV audit trail passed five
tests and an actual original/correction/invalid-update scenario. Historical
views exclude captures whose processing completed after the selected cutoff.

The Linux suite records 57 tests: 53 passed, three skipped and one missing
Markdown dependency error. All 42 rule subtests passed. PyPI DNS is unavailable;
the constrained installer did not install packages. Windows DPAPI, DuckDB and
Jinja2-dependent tests stay explicit. The earlier Windows receipt is retained.
During that recovery the available desktop showed Linux, so the user's Power
BI window and AWS login on the PC were unavailable in that workspace.

## Windows return

M15 was downloaded with its exact archive digest verified, then compared with
M14 and the current local files. Twenty-four changed files were applied with
backups; no conflicts or private-data replacements occurred. Linux validation
was retained separately. The new Windows run passed 57 of 58 tests, with only
DuckDB skipped. Ruff, Python compilation and JavaScript syntax passed.
The fresh 100-capture SQLite run, all 15 rebuilt table contents, five-page
Power BI source generation, catalog build and NAV correction demo passed.

The constrained installer initially rejected the configured proxy. Its policy
now retains that proxy and permits only HTTPS requests/tunnels to the two
PyPI hosts. Two offline tests cover transport acceptance and unrelated
destination rejection. A guarded official PyPI HTTPS request returned 200.
Automatic approval review then stopped installation over a separate Visual
Studio telemetry connection with an unknown payload. Installation remains
incomplete and was not retried after that rejection. The computer-control
client reports an unavailable native pipe, so Power BI refresh/export remains
unverified despite restored file and command access. No new AWS/Gemini/Polly
request was attempted through another route after the existing review blocks.

## Guarded Gemini verification

A new isolated Google-only check passed the structured readiness request with
gemini-3.8-flash. The network policy was tested to exclude both PyPI and
unrelated hosts when configured for Google. The subsequent full evaluation
was interrupted by automatic approval review over unrelated Visual Studio
telemetry with an unknown payload. It has no completed case results and no
accuracy score. The evaluator now journals each completed case and raw
response, plus an atomic progress summary. Interruption and completion tests
passed. The one successful readiness call is not a full assistant evaluation.

A local Power BI API check found a listening endpoint candidate. The
registered query provider was missing; an installed Office ADOMD client could
load but failed authentication before reading model metadata. No model
refresh or permission change was performed. Native desktop control still
reports an unavailable pipe, and visual/native PDF acceptance remains open.

## Portable publication history

The release exporter continues the existing M15 recovery history in a separate
temporary repository. It stages only the public checkpoint allowlist, rejects
recognizable credential patterns, creates an actual current-date commit/tag,
then verifies a fresh clone, Git object integrity and every public file's
content before replacing the bundle. Generated evidence/model bytes must be
identical; ordinary text may receive Git's declared LF normalization.
The original checkout's Git metadata and private credentials are untouched.
The build receipt records the resulting commit, tag, source hashes and bundle
digest. GitHub publication remains deferred.

Power BI's installed Excel ADOMD client also rejected an explicit normal
Windows-authenticated connection before metadata access. Its model, report
refresh and native PDF export remain unverified. No blocked external service
request was repeated during this publication-history work.

## M19 local assistant acceptance

Five observed local failures were caused by missing common wording for closed
tickets, latest trust, latest evidence coverage, 30-day ranking eligibility
and low-trust histories. Bounded intent rules now resolve these concepts to
the existing fixed reviewed queries. Negations, conflicting query intents,
detected unsupported filters and explicit mismatched horizons are declined.
The forbidden-operation guard and isolated read-only query boundary remain
in force. Fifteen additional paraphrases use nonempty discriminating data;
seven unsupported/conflicting requests, three adversarial requests and a
grounded definition are also checked.

The 48-case development regression set now passes 48/48, versus the earlier
43/48. Its failures informed the changes, so this is not an unseen-question
accuracy claim. Earlier measured evidence remains in M18. A brief Windows
access error occurred during atomic progress replacement; a bounded same-path
retry resolved it. Tests cover temporary locks, persistent denials and
unrelated permission errors without changing permissions.

The full Windows suite ran 71 tests: 70 passed and one DuckDB-dependent test
was skipped. All 42 rule checks passed. Ruff, Python compilation and
JavaScript syntax passed. A separate fresh 100-capture SQLite fixture
rebuilt all 15 tables with matching logical content, generated five-page
Power BI source, built the catalog and passed all 48 local development cases.
The native desktop-control connection remains unavailable. Existing external
review blocks and elapsed-time evidence gates are still open; no rejected
service operation was retried.

## M20 complete toolchain installation command

`scripts/complete.ps1 -InstallOnly` installs all declared project extras,
including the presentation dependencies that the original completion command
omitted. It runs `pip check`, verifies installed distribution versions and
writes a toolchain receipt only after those operations succeed. The switch
cannot be combined with offline, Gemini or deployment mode; it returns before
release checks and service calls. The existing Python, AWS CLI, Git, Node and
Power BI installations do not need to be repeated.

The PowerShell file was syntax-checked with the installed parser, and its
embedded receipt Python was compiled without execution. The actual package
installation remains unverified because the prior automatic-review rejection
still applies. No new installed-package receipt or external success is claimed.

## M21 installed toolchain and native DuckDB fixes

The user completed the install-only command. Its receipt lists the actual
package versions; a separate `pip check` confirmed no broken requirements.
The release run then exposed DuckDB treating the `at` audit field as a reserved
word. Schema creation, migration, insertion and Parquet restoration now quote
registered identifiers consistently. Native tests exercise both audit tables,
legacy-column migration, capture processing, partitioned Parquet and complete
15-table CSV/JSONL/Parquet restoration. The full installed-runtime suite passes
all 74 tests with no skips. All 42 rule checks pass.

YAML lint found CRLF generated files on Windows. Both metadata generators now
write explicit LF; a regression starts from a CRLF template and proves all
four generated artifacts are byte-stable across repeated generation. YAML
lint and CloudFormation lint pass. No AWS redeployment was performed.

Automatic approval review interrupted the broader release checker and a
separate local DuckDB acceptance run. The latter denied Python network access
and child processes before third-party imports; its policy self-test passed.
It was stopped before completing the fresh pipeline or starting dbt, and has
no completed stage results. The telemetry's payload and source process remain
unknown; no blocked service request was repeated or attributed to DuckDB/dbt.
Native desktop control still reports an unavailable pipe. Model execution,
SQL lint, external checks and native Power BI acceptance remain pending.

Editable installation also created package build metadata under `src`.
Checkpoint export now excludes `.egg-info` and `.dist-info` directories,
matching their generated nature and the Git ignore rules. The public
credential-handling source remains included. The checkpoint regression checks
both requirements before the portable history is rebuilt.

## M22 native SQL component acceptance

All fifteen project model queries and their actual fact-key macro now execute
directly on native DuckDB hand fixtures. The tests compare returned column
names and types with the generated model contracts. All seven existing
singular SQL checks return no violations on those fixtures. Nonempty result
assertions verify capture-grain facts and corrections, latest scheme metadata,
measured scorecard counts, exclusion of low-trust rankings and aligned
Direct/Regular windows. An injected duplicate dimension is detected by the
existing fanout query. Incident de-duplication, three-pass recovery, reopening
and accepted exceptions are exercised on SQLite and DuckDB.

The full suite passes 75 tests with no skips. Its native evidence receipt is
generated from actual subtest outcomes and includes exact SQL source hashes.
It explicitly records that the dbt runner, snapshot lifecycle, full native
100-capture fixture and Athena were not executed by these component tests.
The earlier execution/desktop blockers are not cleared by this result.

An additional read-only diagnostic scan inspected recent Code and Power BI
trace files without printing their contents or credentials. It found no
matching endpoint record that established the source of the rejected telemetry.
The desktop project service returned an application error. No rejected
operation was retried. A resume document preserves the exact remaining work
and points to official connection troubleshooting without changing security
or approval controls.
