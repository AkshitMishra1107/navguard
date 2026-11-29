# Synthetic drill 2: Negative NAV

This is an injected fault in a fictional demonstration, not a real AMFI incident.

- Detection: `R-VAL-01`, scope `900001`.
- First seen: 2026-10-10T18:00:00+00:00.
- Last observed failure: 2026-10-10T18:00:00+00:00.
- Current lifecycle state: closed.
- Verified closure: 2026-10-13T18:00:00+00:00.

## What happened

The demo deliberately replaced one NAV with -10.0000.

## Impact and response

The row stayed visible in staging and was excluded from valid facts; the quality result remained in the window trust overlay. Raw bytes and control evidence were retained. The same rule/scope
key prevented duplicate local tickets. Subsequent clean captures exercised
the three-measured-pass recovery requirement.

## Root cause and prevention

Root cause: deliberate synthetic fault injection in `src/navguard/demo.py`.
Tests in `tests/test_rules.py` and the pipeline lifecycle suite exercise the
corresponding control and recovery behavior. This drill must never be counted
as a reviewed real source incident in the resume evidence ledger.
