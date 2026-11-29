# GitHub publication

Publication was authorized on 30 November 2026 IST. Repository: [AkshitMishra1107/navguard](https://github.com/AkshitMishra1107/navguard). The release is reviewed through [pull request 1](https://github.com/AkshitMishra1107/navguard/pull/1).

The original foundation commit `164c021` is preserved. Normal authorized Git writes now work; no filesystem permissions were weakened. The separate recovery Git bundle and saved checkpoint archives retain their distinct provenance.

## Release procedure

1. Run the constrained local checks and `scripts/complete.ps1 -VerifyOnly`. Inspect actual receipts.
2. Stage the public allowlist and run `scripts/check_repository.py` against the actual Git-tracked set. Exclude private captures, credentials, the original Word specification and the operator handoff.
3. Push the feature branch and open a pull request. Require the stable `ci` gate. Fix failures without weakening checks.
4. Squash-merge only the verified head. Observe main CI and the subsequent same-commit Pages deployment.
5. Tag the verified main commit, publish source/checkpoint release assets with checksums, and verify their downloads.
6. Remove disposable caches and scratch output with the cleanup tool. Preserve private data, environments and immutable milestones.

Main protection is configured to require current passing `ci`, pull requests, linear history and resolved conversations; force pushes and deletion are disabled. Squash-only merges and branch cleanup are configured. This solo-maintainer repository currently requires zero approving reviewers; set one when a second maintainer joins.

GitHub Pages is configured for Actions and `NAVGUARD_PAGES_ENABLED=true`. Its configured URL is [the synthetic catalog](https://akshitmishra1107.github.io/navguard/); a configured URL alone does not establish deployment success. Check the actual Pages run.

AWS deployment and live processing are disabled by their repository-variable gates. Do not publish real NAV data or enable capture as part of release packaging. Read [DATA_NOTICE.md](../DATA_NOTICE.md).

Saved milestone manifests and the verified index are in source. A release archive packages the original checkpoints after integrity and credential checks. Those archives may retain historical machine paths and prior test outcomes; they do not contain a newly fabricated commit chronology.
