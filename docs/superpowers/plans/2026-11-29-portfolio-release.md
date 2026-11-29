# NAVGuard portfolio release implementation plan

> **For agentic workers:** Execute inline using superpowers:executing-plans and verification-before-completion.

**Goal:** Deliver a reproducible, tested portfolio release with useful CI/CD, safe public assets, preserved milestone provenance, and a published GitHub repository when authenticated access permits.

**Architecture:** Retain the Python ingestion/control engine, DuckDB warehouse, dbt models, static catalog, Power BI source and disabled-by-default AWS SAM deployment. Separate local release acceptance from optional cloud services and evidence requiring elapsed time.

**Tech stack:** Python 3.12, DuckDB, dbt, GitHub Actions, SAM, HTML/CSS/JavaScript.

**Spec:** Existing docs/brd.md, DATA_NOTICE.md and user instructions in this chat.

## Global constraints

- Preserve existing work, private data, credentials and immutable milestone archives.
- Publish fictional demonstration data only; do not enable live capture.
- Never fabricate commits, dates, cloud verification or operating history.
- Use the existing checkout for implementation; its protected .git stays untouched. Continue verified portable Git history in a writable publication checkout.

## Review focus

- Fresh clones must run the same checks as CI without credentials.
- dbt rebuilds and snapshot changes must preserve correct history.
- Reusing a public output directory must never retain private/stale assets.
- Deployment must consume a successful check of the same commit and use OIDC with environment protection.
- Milestone exports must verify archive hashes and exclude private/build artifacts.

## Tasks

### Task 1: Complete native acceptance

- [ ] Run baseline tests and measure coverage.
- [ ] Build a fresh 100-capture DuckDB demo; run dbt build, docs, SQL lint and SAM validation.
- [ ] Reproduce and fix actual failures with regression tests.
- [ ] Add a portable local acceptance runner covering repeated dbt builds, SCD history, model/core parity, export restoration, assistant evaluation and static publication.

### Task 2: Harden public output and engineering checks

- [ ] Test public-output reuse and path safety before changing the implementation.
- [ ] Prevent stale assets, private documentation and stale dbt manifests from entering public bundles.
- [ ] Add deterministic, reviewed dependency constraints and CI across supported Python/platform combinations.
- [ ] Add security scanning, build/package checks, artifact evidence, and deployment gating for the same commit.

### Task 3: Clean handover and release provenance

- [ ] Replace contradictory entry-point docs with verified setup, architecture, CI/CD, status and resume guidance.
- [ ] Add contribution/security guidance and safe cleanup tooling, preserving data and milestones.
- [ ] Verify every saved milestone hash and provide a public milestone index.
- [ ] Run final checks; inspect public source; continue portable Git history with real commits and a release tag.

### Task 4: Publish and observe

- [ ] Find or create AkshitMishra1107/navguard using authenticated GitHub access.
- [ ] Push verified public source and milestone provenance; enable required checks/protection and synthetic Pages.
- [ ] Observe CI/CD to completion and fix failures. Record any account/permission blockers precisely.

## Execution ledger

- Baseline: 75 tests and 145 subtests pass; coverage 77%.
- User explicitly authorized creating a repository if none exists and including saved milestones.
- Public source is copied through the existing allowlisted bundle exporter; no private .git ACL changes.
- Ruling: authorized elevated normal Git commands now succeed, so use the original checkout's real feature branch and preserve foundation 164c021; no ACL or protection changes. Keep the separate recovery bundle and immutable archives.
- Tasks 1–2 locally verified: native dbt lifecycle and recovery acceptance; real-source compatibility; 50,000-scheme benchmark; independent review produced concrete integrity/publication fixes, each reproduced and tested.
- Public handoff excludes docs/RESUME_NAVGUARD.md. Historical manifests remain immutable; older saved source may contain machine paths, which are not credentials.
