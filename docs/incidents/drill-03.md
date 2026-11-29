# Synthetic drill 3: Corrupted ISIN

This is an injected fault in a fictional demonstration, not a real AMFI incident.

- Detection: `R-VAL-03`, scope `900001`.
- First seen: 2026-11-04T18:00:00+00:00.
- Last observed failure: 2026-11-04T18:00:00+00:00.
- Current lifecycle state: closed.
- Verified closure: 2026-11-07T18:00:00+00:00.

## What happened

The demo deliberately replaced an identifier with INVALIDISIN.

## Impact and response

Identifier validity controls failed without attributing an upstream fault to any real fund house. Raw bytes and control evidence were retained. The same rule/scope
key prevented duplicate local tickets. Subsequent clean captures exercised
the three-measured-pass recovery requirement.

## Root cause and prevention

Root cause: deliberate synthetic fault injection in `src/navguard/demo.py`.
Tests in `tests/test_rules.py` and the pipeline lifecycle suite exercise the
corresponding control and recovery behavior. This drill must never be counted
as a reviewed real source incident in the resume evidence ledger.
