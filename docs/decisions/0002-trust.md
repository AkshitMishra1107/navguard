# ADR 0002 — Score measured evidence and expose coverage

Status: implemented and fixture-tested. Role: data owner / steward.

Use the supplied starting weights: completeness/validity 0.20 each and
uniqueness/timeliness/consistency/accuracy 0.15 each. Normalize only over
dimensions with applicable evidence. Always publish rule and dimension
coverage alongside the numeric score.

An unavailable reference check is skipped. It never produces an accuracy pass.
A scheme's history window uses the minimum observed trust, including quality
results for quarantined rows. This prevents deleting bad values from making
a ranking look more trustworthy. Critical failures suppress publication.

Thresholds and MAD floors remain provisional. Tune only after reviewing live
update behavior and 100 labelled anomaly flags; retain the labelled sample
and any observed failures rather than optimizing a resume number.
