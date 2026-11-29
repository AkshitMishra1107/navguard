# Demonstration insight memo

The fictional dataset demonstrates how controls change the interpretation of
an analytics output. These findings describe software behavior on test data,
not the Indian mutual fund market.

1. A duplicate row can preserve a mathematically correct NAV while breaking the
   uniqueness contract. The duplicate drill retains both source lines, one fact
   grain and a visible incident; a successful parser alone would miss the issue.
2. Removing an invalid NAV must not improve a fund's apparent reliability.
   The negative-value drill quarantines the value while retaining its controls
   in the history-window trust calculation.
3. One hundred observed days do not establish a one-year return. The explorer
   leaves unsupported horizons unavailable and explains the missing history.

A live memo must be rebuilt from permitted observations and independent
references. Candidate questions are dormant-row share, missing labels by
category and aligned Direct/Regular gaps. No live finding or anomaly precision
has been measured in this session.
