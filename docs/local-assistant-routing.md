# Local assistant routing

The private CLI can answer common descriptive questions without an API key.
It maps recognized wording to reviewed, fixed SQL and runs that SQL through
the existing isolated read-only mart boundary. It does not generate new SQL.

| Question | Result |
|---|---|
| How many incidents passed verification? | Count of closed incidents; open and awaiting-verification incidents are excluded |
| Show the mean score for the newest capture | Average trust in the newest capture, excluding earlier captures |
| Give rule evidence for the last capture | Latest average evidence coverage, independently of trust score |
| Count qualified funds for 30 days | Count eligible for the fixed 30-day horizon |
| List histories in the low-trust band | Scheme, horizon and trust score for Low histories |

Hyphenated day counts and trust phrases are normalized. A query request is
resolved before generic glossary terms such as Scheme. Definitions and rule
explanations remain grounded in their original sources. Requests involving
investment advice, secrets or writes still reach the refusal guard first.

The router declines conflicting intents, negation, detected unsupported
filters and an explicit horizon that differs from its fixed SQL. For example,
`Count qualified funds for 90 days` is not silently answered with a 30-day
count. This is a narrow deterministic helper; arbitrary phrasing and every
possible filter are not supported.

The original 48-case development set had five failures. Those failures informed
this change. The new score is therefore a development regression measurement,
not independent or unseen-question accuracy. Tests also exercise 15 additional
paraphrases against discriminating nonempty fixtures, seven ambiguous/filter
requests, three adversarial requests and a glossary explanation. The fixtures
have different old/latest scores, different trust/coverage values, both open
and verified incidents, and different eligibility counts across horizons.

Evaluation writes per-case evidence before updating its atomic progress file.
A Windows sharing/access-lock error receives at most three short retries
(350 ms total delay). Persistent denials and other permission errors stop the
run; access rights are never changed. Fault tests verify successful atomic
replacement after a temporary lock and preservation of the original progress
file after a persistent denial.
