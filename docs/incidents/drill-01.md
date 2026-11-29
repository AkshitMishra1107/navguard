# Synthetic drill 1: Duplicate source row

This is an injected fault in a fictional demonstration, not a real AMFI incident.

- Detection: `R-UNQ-01`, scope `900001`.
- First seen: 2026-09-15T18:00:00+00:00.
- Last observed failure: 2026-09-15T18:00:00+00:00.
- Current lifecycle state: closed.
- Verified closure: 2026-09-18T18:00:00+00:00.

## What happened

The demo deliberately appended an identical scheme/date row.

## Impact and response

Uniqueness and source-row count controls failed; one unique factual grain was retained, with both staging lines visible. Raw bytes and control evidence were retained. The same rule/scope
key prevented duplicate local tickets. Subsequent clean captures exercised
the three-measured-pass recovery requirement.

## Root cause and prevention

Root cause: deliberate synthetic fault injection in `src/navguard/demo.py`.
Tests in `tests/test_rules.py` and the pipeline lifecycle suite exercise the
corresponding control and recovery behavior. This drill must never be counted
as a reviewed real source incident in the resume evidence ledger.
