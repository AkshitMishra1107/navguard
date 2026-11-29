# Gemini verification

The isolated readiness request completed successfully using
`gemini-3.8-flash`. It returned the requested structured readiness response.
The key was loaded from the local configuration after a Google-only HTTPS
policy was active. No key or generated response text is included in the
public connectivity receipt, `gemini-guarded-check.json`.

The network policy allows the existing configured proxy as transport while
restricting HTTPS requests and tunnels to the selected Google API hostname.
Separate offline tests confirm that PyPI and unrelated telemetry destinations
are rejected in this service-check configuration. Site/user startup hooks
remain disabled for the check.

The full evaluation was then started against a separate snapshot of the
synthetic SQLite fixture. Automatic approval review interrupted the operation
over an unrelated Visual Studio telemetry request with an unknown payload.
No completed case result was recorded. No Gemini accuracy score is claimed,
and that evaluation has not been retried after rejection.

The evaluator now persists each completed result and raw response in private
progress journals before invoking its progress callback. An atomic progress
summary records attempted/planned cases and the completion flag. Tests
simulate interruption after two of three cases and verify that both measured
results and responses survive without a false completion claim. Completed
evaluation output retains the existing CSV, JSON and raw-response formats.

Readiness, a full 144-case evaluation and model accuracy are separate claims.
Adversarial refusals may be handled by local guards without contacting Gemini,
so the eventual score evaluates the combined assistant rather than the model
alone. The public browser helper remains a catalog lookup.
