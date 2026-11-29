# Portable recovery

The Windows desktop connection became unavailable. The source was recovered
from the immutable M14 package and its complete SHA-256 was checked before
extracting it. Original private files, credentials and Git metadata were not
copied. Recovery does not change the files on the user's PC.

`scripts/check_portable.py` creates a new synthetic SQLite fixture and runs
actual local commands for status, NAV lineage, analytics, incidents, assistant
explanations, read-only queries, write refusal, all 48 local evaluation cases,
JSONL export and restoration. It compares logical content in all 15 tables and
generates a separate five-page Power BI project. Its public receipt is
`docs/portable-verification.json`; raw fixtures and diagnostics remain private.

The Markdown renderer is loaded only when building the documentation site.
Warehouse bundle extraction, Power BI source generation and core pipeline
verification can therefore run independently of that renderer.

The final Linux suite records 57 tests: 53 passed, three skipped, and one
documentation-build error because markdown-it-py is missing. The skipped
checks require Jinja2, DuckDB and Windows DPAPI. All 42 rule subtests passed.
The earlier Windows result (50 passed, one DuckDB skip) is retained separately
in `docs/validation-windows-m14.json`. Current Linux results are not reported
as equivalent to that complete Windows run. Ruff is unavailable here;
Python compilation and JavaScript syntax checks ran successfully.

A single constrained package-setup attempt used Python isolated/no-site mode,
binary wheels, an explicit PyPI index and network allowlisting. Its offline
test proves unrelated DNS and unapproved connections are denied. PyPI DNS
returned a temporary resolution failure, so no dependencies were installed.
No proxy, TLS, firewall or approval settings were weakened. No alternate
download route was used after that failure.

## Git recovery

This recovered source gets a new local Git root and one real M15 milestone
tag. It does not reconstruct the original Windows Git objects or backdate
commits. Publication remains deferred. The self-contained bundle is included
under `output/release/NAVGuard_Git_History.bundle` in M15.

Generated evidence and Power BI files preserve their exact bytes across Git
checkouts. Automatic CRLF conversion initially changed their recorded hashes;
path-specific Git attributes fix that. The bundle is verified through a fresh
clone, including the saved evidence and model digests.

To inspect the recovered history without overwriting the original project:

```powershell
git clone .\NAVGuard_Git_History.bundle navguard-review
cd navguard-review
git log --oneline --decorate
```

Use the actual extracted bundle path when running the first command. The
original project's private databases, captures and encrypted key remain on
the original Windows computer.

## M16 return to the original PC

The M15 archive was brought back to Windows and compared with the M14 base
before applying changes. Twenty-four files were updated with backups and no
conflicts. Private data, encrypted credentials and original Git metadata were
preserved. The Git bundle remains the M15 recovery history; the M16 source
snapshot contains the subsequent Windows changes.

The Windows run passed 57 tests with one DuckDB skip. The catalog, fresh
100-capture fixture, 15-table content rebuild and NAV correction demo passed.
The missing Linux Markdown dependency no longer blocks the local catalog.
Ruff, compilation and JavaScript syntax checks passed.

The guarded installer was corrected to honor the existing configured proxy
without changing proxy settings. Only approved PyPI HTTPS targets are allowed
through it; unrelated tunnels and untunneled proxy requests are rejected.
Two isolation tests passed, and a guarded PyPI metadata request returned 200.
Automatic approval review then stopped package installation because of a
separate Visual Studio telemetry connection with an unknown payload.
The desktop-control client's native pipe is unavailable. These remaining
blocks are independent of the successful source synchronization and tests.

## Continue the portable Git history

`scripts/build_git_bundle.py` starts from the saved recovery bundle and copies
the current public checkpoint files into a separate temporary repository.
It never edits the original checkout's `.git` directory. The new commit and
milestone tag use the actual execution date. Before replacing the bundle, it
clones the candidate, runs `git fsck --full`, checks its complete tracked file
set and compares every file's content. Generated evidence and Power BI files
must retain their exact bytes. Git's declared LF conversion is permitted for
ordinary source text and is listed explicitly in the build receipt.

The latest bundle contains the Windows-return and Gemini-readiness changes.
Its commit/tag, digest and file hashes are in
`docs/git-bundle-verification.json`. Earlier M16/M17 archives remain their
original snapshots; this operation does not invent retrospective commits.

```powershell
git clone .\output\release\NAVGuard_Git_History.bundle navguard-review
cd navguard-review
git log --oneline --decorate
```

The bundle contains public source and synthetic presentation assets. It does
not contain the local database, API key, AWS credential cache or a GitHub
remote. Publication is still reserved for later.
