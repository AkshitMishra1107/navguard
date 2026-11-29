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
