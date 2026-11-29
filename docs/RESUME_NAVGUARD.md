# Continue NAVGuard

Continue the existing project in:

`C:\Users\akshi\OneDrive\Documents\TIET\DS\navguard`

Read `docs/release-status.json`, `docs/validation.json`,
`docs/native-model-verification.json` and `docs/PROGRESS.md` before changing
anything. The original specification is the Word document in this folder.
Use the existing source; the project does not need to be recreated.

## Verified state

- The release toolchain is installed in `.venv-release`. Its actual versions
  and successful consistency check are in `docs/toolchain-installation.json`.
- The installed-runtime suite passes 75 tests without skips; all 42 quality
  rule fixture checks pass.
- All 15 model queries execute on small native DuckDB hand fixtures with
  matching column names/types. Seven singular SQL controls and seven native
  behavior checks pass. This is component evidence, not full dbt execution.
- Native capture, partitioned Parquet, reserved-column migration and
  CSV/JSONL/Parquet restoration have regression evidence.
- The earlier full synthetic SQLite fixture has 100 captures and a content-
  matching 15-table restoration. Local assistant development evaluation is
  48/48 after inspecting and fixing its original five wording failures.
- AWS stack `navguard` was deployed in `ap-south-1`, with capture disabled.
  Three post-deploy checks passed; the rest remain incomplete.
- Gemini readiness passed. Full 144-case Gemini evaluation is incomplete.
  One of nine Kajal Polly narration clips exists; the remaining eight do not.
- Power BI source has five pages. Native refresh, visuals and PDF export are
  unverified. The existing PDF/video are the M12 rendered CLI presentation.

## Required execution repair

Longer release/local checks were rejected by automatic approval review over
unsolicited Visual Studio telemetry with an unknown payload and source. A
local-only attempt denied Python network and child processes before package
imports, but review still interrupted it before dbt started. Do not retry
rejected operations unchanged or use another transport to evade the review.
No completed native full-fixture or dbt result is claimed.

Desktop control reports `native pipe unavailable`; desktop app services return
application errors. Windows command/file access works. The connection client
needs diagnosis or reconnection. A refreshed desktop session may repair its
control connection; it does not override security or approval restrictions.

Official references:

- [Local and cloud environments](https://learn.chatgpt.com/docs/environments/modes)
- [Connection troubleshooting](https://learn.chatgpt.com/docs/reference/troubleshooting)
- [Windows Codex troubleshooting](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

The documented local workflow uses the ChatGPT desktop app, Codex, and
`Work in > This computer` with this existing folder. The official fresh-chat
advice addresses a Trusted RPC browser error; the current pipe error is
different, so that is a diagnostic option rather than a proven fix.

## Remaining acceptance after repair

1. Complete the real DuckDB fixture, dbt build/snapshot lifecycle, dbt docs,
   SQL lint and SAM validation. Component SQL checks do not replace these.
2. Finish AWS service verification and synthetic Athena dbt/parity checks.
3. Complete Gemini evaluation and the remaining Polly clips; replace the
   good video only after all required audio and video checks pass.
4. Open the corrected Power BI project, refresh, check slicers and visuals,
   save PBIX and export the native PDF. Review the browser catalog.
5. Preserve honest live-evidence gates: source review, actual operating
   history, real reviewed incidents and independent reproduction. Synthetic
   fixtures do not establish 60 live operating days.
6. GitHub publishing is deferred by the user. Preserve milestones and prepare
   the public source; do not push or enable live capture automatically.

## Private state and milestones

The local Gemini key is already stored with Windows DPAPI. AWS CLI profile is
`navguard`, region `ap-south-1`. Do not request another key, print credentials,
copy protected AWS caches, change access rights or weaken security controls.

The original `.git` is read-only. Immutable source checkpoints and a separate
verified portable Git bundle preserve development. Use the existing
`scripts/checkpoint.py` and `scripts/build_git_bundle.py`; do not backdate
commits or modify protected Git metadata. Existing public artifacts and
private source data must remain distinguishable.
