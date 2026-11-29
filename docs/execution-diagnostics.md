# Execution diagnostics

This records observations from 29 November 2026, without identifying a cause
that was not observed.

- Automatic approval review reported unidentified Visual Studio telemetry
  during package installation, Gemini requests, AWS verification and the local
  server. It did not provide the exact destination, payload or originating
  process. The user's informed approval did not clear the rejection.
- Telemetry opt-out variables and a Python runtime with site initialization
  disabled did not resolve that review rejection. No unchanged retries are
  scheduled. Certificate validation, proxy configuration, firewall protection
  and managed filesystem permissions have not been weakened.
- Relevant local sandbox logs did not identify the reported destination.
  Process tracing through CIM and some application registry reads were denied.
  There is insufficient evidence to attribute the request to project code or
  to an unrelated background application.
- Both available Python runtimes were inspected without installing packages.
  Neither has installed DuckDB, dbt adapters, boto3 or PyArrow distributions.
  A `dbt` namespace found from the working directory is not an installed dbt
  runtime. The bundled dependency-location service returned an application
  error; its installed PDF tools were located from their registered commands.
- Power BI Desktop initially was not exposed in the app inventory or standard
  install locations. After the user opened it, the native window was visible.
  Permission to control it timed out before the project could be opened.
  A subsequent control attempt reached the desktop API but reported that the
  window was minimized. Launching the observed app did not restore it. The
  user was asked to restore the window. Native project opening, refresh and
  export cannot be marked complete.
- Installed ReportLab, Pillow, Poppler, FFmpeg and the Windows speech engine
  supported an offline presentation build. No external API was used for its
  narration. Its PDF was rendered and inspected; the MP4 was fully decoded.

The remaining external runs need review details or a permitted execution
environment. Another API key or repeated AWS sign-in does not diagnose the
unidentified telemetry request.

## Polly request

The user's refreshed AWS session successfully listed Kajal's neural en-IN
voice in ap-south-1. One synthesis request returned a valid 24 kHz MP3 for the
first fictional scene. Automatic approval review then stopped the narration
script, naming `dc.services.visualstudio.com` as the unrelated destination.
The reported payload and originating process remain unknown. That endpoint
name is new review evidence; it does not establish that NAVGuard sent it or
that it was harmless. The remaining eight speech requests were not retried.
The existing fully verified video has been retained with its Windows voice.

## Export/rebuild investigation

The stronger content comparison initially flagged `analytics_metrics` even
though its 48 named rows were identical. The original database had migration
columns appended in a different physical order. The comparator now selects
columns canonically by name and preserves duplicate row counts. A regression
test reproduces that layout difference. The recorded JSONL rebuild then
matched all 15 tables, including 32,800 quality-result rows.

## Native Power BI model investigation

After the window was restored, native Power BI opening reported:
"The 'NAV' measure cannot be created because a column with the same name
already exists." The generated `nav_history` table had a `nav` column and a
`NAV` measure. A case-insensitive name assertion reproduced the failure.
Renaming the measure and its chart binding to `Selected NAV` made the check
pass; the generator now rejects future collisions before writing that table.

The next native inspection was blocked by the desktop capture API:
`IGraphicsCaptureItemInterop.CreateForMonitor` failed with `0x80070057`.
Maximizing the window did not resolve it, and accessibility text was also
unavailable. The corrected source was generated and tested, but native
refresh, PBIX saving and PDF export are not inferred from those checks.

## M16 Windows return

File and command access to the original Windows workspace was restored. The
desktop-control client reports that its native pipe cannot be found; the
documented native client could not connect either. No further blind UI input
was attempted. The original data and encrypted credentials remain present.

The constrained installer first blocked a DNS destination that was confirmed
to be the system's configured proxy, rather than a requested PyPI host. The
policy was corrected to honor that existing transport and constrain HTTP
requests and proxy tunnels to approved HTTPS PyPI targets. Two offline policy
tests passed, and the official PyPI metadata endpoint returned HTTP 200.
Automatic approval review then interrupted dependency installation, reporting
an unrelated Visual Studio telemetry connection with an unknown payload. The
latest rejection did not identify the originating process. No package install
completion, real DuckDB/dbt execution or new external service success is inferred.

## M17 guarded service checks

A Google-only isolated readiness call returned the requested structured
response on gemini-3.8-flash. Its full evaluation was started against a
separate 100-run synthetic snapshot, then automatic review stopped the
operation over unrelated Visual Studio telemetry with an unknown payload.
No completed evaluation case was recorded. The review did not identify the
originating process; a local Office SDK probe overlapped in time, so the
telemetry is not attributed to Gemini, that SDK or another application.
The rejected evaluation was not rerun.

A local Power BI endpoint candidate was listening. The standard MSOLAP
provider was not registered. An installed Office ADOMD library loaded but
failed authentication before catalog metadata could be read. No authentication
bypass, impersonation, permission change or model refresh was attempted.
The native desktop-control pipe remains unavailable.

## Local evaluation checkpoint locking

A local evaluation reached an atomic progress replacement and received
Windows error 5 (access denied). The target did not have a read-only file
attribute. Its originating lock/process was not established. A bounded
same-path retry subsequently allowed the full 48-case local run to complete.
This handling retries Windows sharing/access errors at most three times,
with 350 ms total delay, and never changes permissions or falls back to an
unprotected path. Persistent and unrelated denials remain failures. Fault
tests verify both successful replacement and preservation of the previous
checkpoint when the denial persists.

## Installed release toolchain

The user completed the installation command and its installed-version receipt
was read. A separate `pip check` passed. The installed native DuckDB first
exposed an unquoted reserved `at` audit column; quoting registered identifiers
fixed creation, migration, insertion and Parquet restoration. All 74 installed
runtime tests now pass, with no skips. Windows-generated CRLF YAML files also
failed lint; explicit LF generation fixed that, and a regression verifies
repeatable bytes from a CRLF template. YAML and CloudFormation lint pass.

The broader release checker was interrupted by automatic approval review.
A local-only acceptance script then denied Python network operations and
child processes before loading third-party packages. Its policy test passed,
but automatic review still interrupted the fresh DuckDB fixture before dbt
started. The saved receipt has no completed check results. Twelve capture
metadata files were present; that count is not proof of twelve completed
runs or a completed 100-capture fixture. There were no recorded blocked Python
network events in the last saved checkpoint. This does not identify or clear
the unknown telemetry request reported by review. Read-only cache/process
checks did not establish its origin, and no cloud/API request was retried.

The native desktop-control pipe remains unavailable after installation. No
new model refresh, native report review or PDF export is inferred.
