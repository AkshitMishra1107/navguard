# Phase 0 findings

The source's publication terms are the first unresolved feasibility issue.
No persistent live AMFI collection was started by this implementation session.

| Check | Evidence / status |
|---|---|
| Official download options | Complete, open-ended, close-ended, interval reports listed on the AMFI NAV download page |
| Historical limit | Official download page states a maximum 90-day range |
| Terms | Reviewed 28 Nov 2026; personal/non-commercial scope and restrictions on storage/publication require resolution |
| Actual live header | Not observed in this session; six/eight-column formats are registered from the supplied specification |
| Three daily source captures | Not collected |
| Hourly update-time profile for three days | Not collected |
| Ninety-day history for three fund houses | Backfill adapter implemented; live samples not collected |
| Source counts and ten real anomalies | Not measured; synthetic fixtures are not substituted |
| Freshness/volume baseline | Provisional 26-hour SLA, category windows and ±15% 14-day volume band |

The initial anomaly candidates from the supplied plan are missing heading
context, missing labels, dormant rows, mixed valuation dates, zero NAVs,
inconsistent whitespace/case, placeholder ISINs, label conflicts, duplicates
and restatements. These are rule seeds, not findings about a live fund house.

The default scope is the complete daily report only. Known layouts are
explicitly versioned; unknown layouts are quarantined. Category list changes
are nonbreaking events distinct from header/schema changes.

Proceed with live observation only after the data-use position is resolved.
Keep any permitted raw captures and references private. Store permission
evidence, observation times, counts and anomalies here as they are actually
collected, and adjust SLA/thresholds through the decision log.

Sources: [AMFI download page](https://www.amfiindia.com/net-asset-value/nav-download),
[Terms of Use](https://www.amfiindia.com/terms-of-use).
