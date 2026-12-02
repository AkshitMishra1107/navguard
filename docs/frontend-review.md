# NAVGuard frontend review

Reviewed on 2 December 2026 against the [published catalog](https://akshitmishra1107.github.io/navguard/). The frontend is a functional, read-only demonstration of the governance pipeline. It exposes data provenance, quality coverage, trust-aware analytics, and unavailable evidence. The underlying fixture is fictional.

## Captured steps

| Step | View and check | Result |
| --- | --- | --- |
| 1 | Open Overview and inspect the source notice, quality indicators, chart, and coverage context | Working. The demo notice is visible; measured trust and missing coverage are explained separately. |
| 2 | Open Fund explorer and change Horizon from 30 days to 1 year, then restore 30 days | Working. The longer horizon shows insufficient history, unmeasured trust, and no ranking eligibility. The supported horizon shows metrics and a labeled chart. |
| 3 | Inspect Overview at a 390 × 844 phone viewport | Working. Cards reflow into two columns. Navigation scrolls within its own row; no document-level horizontal overflow was observed. |

### 1. Overview

![NAVGuard overview](images/navguard-overview.jpg)

### 2. Fund explorer

![NAVGuard fund explorer with a 30-day horizon](images/navguard-explorer.jpg)

### 3. Phone overview

<img src="images/navguard-mobile.jpg" alt="NAVGuard overview on a phone viewport" width="320">

## Assessment and limits

The main workflow is suitable for presenting a data project: a reviewer can inspect the quality summary, follow a scheme, and see how insufficient evidence affects analytics. The screenshots correspond to the current public demonstration, with data as of 28 November 2026.

Secondary labels are small and muted, particularly in the desktop tables and chart annotations. Stronger text contrast and larger secondary type would improve readability. The chart's text alternatives identify its subject; a full assistive-technology review would also evaluate how a reader accesses individual chart values.

DOM inspection confirmed named scheme/horizon controls and meaningful chart names. No browser console errors were observed during the sampled interactions. Screenshot and DOM checks do not establish complete accessibility compliance or production operating history. See the [implementation guide](implementation-guide.md) and [evidence ledger](evidence-ledger.md) for the backend and verification scope.
