# GitHub publication checklist

Nothing has been pushed. The intended repository name is `navguard` and the
user asked to publish later.

1. Read `DATA_NOTICE.md`. Keep the public demonstration fictional unless
   permission for real outputs is established.
2. Verify `.gitignore` excludes `.env`, raw data, databases, exports, credentials,
   generated public files, the supplied Word document and local milestone archives.
3. Run `python scripts/verify.py`, `ruff check`, `yamllint`, the real DuckDB demo,
   `dbt build`, SQL lint and SAM validation. Record unresolved skips honestly.
4. Review `git status --short` and `git diff --cached`; scan staged text for keys
   and personal/private source files. The initial foundation commit is `164c021`.
5. Once writes to `.git` are available, create commits from the remaining source.
   Local archives in `.milestones/` and hash manifests in `milestones/` preserve
   the intermediate source checkpoints. Do not fabricate old commit dates.
6. Create the intended GitHub repository and add its exact remote URL. Push only
   after choosing visibility and reviewing staged contents.
7. Configure required CI status checks and branch protection on main. Workflows
   provide gates; branch protection must actually be enabled in GitHub settings.
8. Enable Pages from GitHub Actions and run `pages.yml` to publish the synthetic
   catalog. Add the observed URL to the README only after deployment succeeds.
9. Add OIDC/repository variables only when cloud operation is ready. All live and
   deployment workflows are disabled by repository-variable gates by default.

Suggested commit groups: pipeline/control engine; dbt contracts and lineage;
analytics/catalog/assistant; cloud automation; validation/documentation.
The snapshots record actual content, not retroactively fabricated development.
