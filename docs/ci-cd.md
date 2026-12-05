# CI and delivery

`Quality gates` runs on pull requests and main pushes. The stable `ci` job requires every upstream gate to succeed, including cancelled or failed matrix children.

| Gate | Contract |
|---|---|
| quality | Ruff, YAML/JavaScript syntax, metadata regeneration and drift, actual rule/test evidence, secret/publication checks |
| tests | Python 3.12/3.13 on Linux and Windows, JUnit and coverage artifacts, 75% coverage floor |
| acceptance | Fresh 100-capture DuckDB fixture, 15 models and dbt tests, repeated-build content, SCD history change, 15-table recovery in three formats, assistant and catalog |
| infrastructure | SAM validation and CloudFormation lint without AWS credentials |
| Security analysis | CodeQL extended Python security queries on PRs, main and weekly |

Every external action is pinned to a verified full commit SHA. Dependabot proposes updates to both actions and Python packages. Job tokens default to read-only; OIDC and Pages privileges are limited to delivery jobs.

`deploy.yml` and `pages.yml` listen for a successful `Quality gates` run from a main-branch push in this repository. They check out its exact `head_sha`. Fork PRs cannot trigger privileged deployment. Deployments are serialized. AWS uses the `production` environment and `NAVGUARD_DEPLOY_ROLE`; capture and data-use acknowledgment remain false.

Enable `NAVGUARD_PAGES_ENABLED=true` only after configuring GitHub Pages for Actions. Enable `NAVGUARD_DEPLOY_ENABLED=true` only after reviewing the environment, OIDC trust and account budget. The nightly and incident workflows have separate explicit enable flags. Never enable live capture as a side effect of publication.

Use separate roles: the runtime OIDC template's default subject permits main jobs; set `EnvironmentName=production` for the deployment role, attach a separately reviewed deployment policy, and restrict the production environment to main. Its environment subject differs from a branch subject.

Repository administration must configure main protection: require `ci`, require the branch to be current, disallow force pushes and deletion, require linear history, and require PRs. With a solo maintainer, use zero required approvals; with a second maintainer use one. Source workflow files alone do not establish that those settings are active.

CI uploads test, coverage, control, dbt and local acceptance artifacts for 14 days. Local receipt JSONs record a specific observed run; current green status must come from the commit's Actions run.

The Pages workflow also runs daily at 22:17 UTC to capture the official Treasury
rate source, verify it, and publish the separate operations page. Scheduled and
manual builds query Quality gates for their exact main commit before building.
The independent 08:47 UTC Treasury watchdog checks the published receipt and
opens an assigned operational issue for stale captures. Treasury capture
artifacts have a 30-day retention period. These jobs use no AWS credentials and
do not enable AMFI collection. See [daily source operations](treasury-operations.md).

SAM and dbt are deliberately isolated: SAM 1.174.1 pins Click 8.1.8, while dbt-core 1.11.17 requires Click 8.3 or newer. `complete.ps1` uses `.venv-release` for the project and `.venv-deploy` for SAM.

Sources: [GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use), [dbt CI guide](https://docs.getdbt.com/guides/set-up-ci).
