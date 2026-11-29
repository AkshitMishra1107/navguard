# Contributing

Use Python 3.12/3.13 and the constrained development install in the README. Keep changes on a feature branch and submit a pull request against `main`.

Before opening a pull request:

1. Run `ruff check src tests scripts ingestion`, `yamllint .`, and `python scripts/verify.py`.
2. For pipeline/model changes, run `python scripts/acceptance.py` and SQLFluff against the same DuckDB fixture.
3. Regenerate metadata with `python scripts/generate_metadata.py` and `python scripts/generate_infra.py`; commit intentional generated changes.
4. Add a failing regression test for behavior changes and record the actual verification result.
5. Run `python scripts/check_repository.py`; keep all live data and credentials out of Git.

Use clear commits describing the problem and resulting behavior. Explain grain, null semantics, historical corrections and recovery behavior when changing models. Record architectural decisions under `docs/decisions/`.

The `ci` status is the required merge gate. Use squash merges, keep branch history linear, and tag releases only after the checks pass. This is a solo-maintainer repository; configure one required approving reviewer when a second maintainer joins. No synthetic test establishes production reliability.
