# Explain this NAV

The audit trail answers a concrete question: which captured value is eligible
for the published NAV history, and what happened to the other values?

```powershell
python -m navguard --backend sqlite trace-nav 900001 --date 2026-11-28
python -m navguard --backend sqlite trace-nav 900001 --date 2026-11-28 --as-of 2026-11-28T18:30:00Z
```

The result retains capture IDs, source line numbers, recorded SHA-256 digests,
original values, accepted-row and file-publication decisions, trust, coverage,
failed controls and recorded revisions. It includes excluded observations.
Private filesystem paths are omitted. A trace reads the warehouse without
changing it or contacting an external service.

The historical cutoff is timezone-aware. Both capture and processing must
have completed by it. Future revisions and controls are excluded, including
those for a capture whose processing had not finished at the cutoff.

The selected history record is the latest accepted, published open-ended
Growth observation. Return and ranking eligibility also depends on the latest
file gate, available horizon and window trust. The recorded hash is displayed;
this command does not rehash raw bytes. Use pipeline replay for that integrity
check. The default display retains 200 capture rows and reports truncation.

## Recorded correction scenario

Run `python scripts/demo_nav_audit.py` to create an independent fictional
three-capture database. Existing demonstration data is preserved.

| Capture | Source NAV | Published-history outcome |
|---|---|---|
| Original | 100.0000 | Available in the earlier historical view |
| Correction | 101.0000 | Replaces the original accepted value |
| Invalid update | -10.0000 | Fails validity; accepted history remains 101.0000 |

`docs/samples/nav-audit-demo.json` contains the executed scenario's results.
Five tests cover corrections, timezone conversion, processing completion,
invalid and unpublished updates, file-level controls, bounded histories,
read-only behavior, input validation and missing evidence.
