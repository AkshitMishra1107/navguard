# Quality framework

Implementation: `src/navguard/quality.py`, `incidents.py` and `pipeline.py`.
Registry: `rulebook/rules.yml`; thresholds: `rulebook/thresholds.yml`.
Every rule dispatches to an actual check; none is a placeholder pass.

The quality runner produces measured pass/fail outcomes or explicit skips.
Rule coverage and dimension coverage accompany the weighted score. File-level
controls apply to affected scheme scores; scheme controls retain their scope.
Run `python scripts/verify.py` for the fault/coverage matrix.

Historical references are AMFI-to-AMFI checks. Only reviewer-recorded issuer
spot checks add independent reference evidence. Synthetic references in the
demonstration do not establish live accuracy.
