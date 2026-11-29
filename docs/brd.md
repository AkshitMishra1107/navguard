# Business requirements

NAVGuard makes source quality and its limits visible before an analyst or
engineer relies on a NAV. It is a portfolio data product, not a trading system.

## Users and decisions

| User | Decision supported | Required evidence |
|---|---|---|
| Fund analyst | Whether a comparison is reliable | History eligibility, trust band and coverage |
| Data steward | Whether to accept or investigate a quality break | Rule, scope, severity, raw provenance and lifecycle |
| Fintech engineer | Whether the dataset contract changed | Registered header, schema version and change log |

The owner accepts targets; the steward triages rules and exceptions; the
engineer maintains ingestion and models; the consumer reviews outputs. Akshit
Mishra performs all four roles and records decisions in that role explicitly.

## Acceptance criteria

Every captured byte is replayable; every nonblank line is accounted for.
Unknown layouts and missing section context fail visibly. Every one of the
42 rules is exercised by a fixture. Missing reference evidence is skipped.
Every failure is retained locally, and Critical failures suppress analytics.
High/Medium tickets can synchronize to GitHub with deterministic identifiers.
Recovery requires three consecutive measured passes; accepted exceptions stay
open for review. Every metric has a trust band and history limitation.

The local path requires no AWS account or Gemini key. The public site is
static and uses fictional data by default. Source data, credentials and raw
evidence values are excluded from publication.

## Assumptions and limits

The source report may change layouts. Known layouts come from the supplied
specification and still require live Phase 0 confirmation. Freshness windows,
MAD floors, holiday lists and volume limits are provisional. AMFI historical
reconciliation is not independent accuracy validation. Actual unattended
reliability, source incident precision, Athena parity and cost must be measured.

The requested 18-week gates are evidence gates. Code has been prepared ahead
of those observations; implementing a feature does not pass an elapsed-time gate.
