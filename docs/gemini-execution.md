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
No completed case result was recorded. A follow-up authenticated model-list
request succeeded. The minimal readiness prompt and a guarded assistant probe
returned HTTP 503 on Gemini 3.8 Flash. The probe returned 503 on 3.7 Flash and
404 on 2.5 Flash. A probe on 3.5 Flash-Lite returned a grounded answer and
the paced benchmark on that model completed all 144 cases. It scored 79,
including 32 of 48 with the examples prompt. The score reflects the combined
assistant on a fixed fictional development set. [Attempt history](gemini-evaluation-status.json) · [Evaluation report](eval-report.md)

The evaluator now persists each completed result and raw response in private
progress journals before invoking its progress callback. An atomic progress
summary records attempted/planned cases and the completion flag. Tests
simulate interruption after two of three cases and verify that both measured
results and responses survive without a false completion claim. Completed
evaluation output retains the existing CSV, JSON and raw-response formats.

The score includes local refusals and validation of generated SQL. Adversarial
refusals may be handled by the local guard before a provider request. The public
browser helper uses catalog lookup.

## Run the guarded check

```powershell
python -I -S scripts/check_gemini_guarded.py --probe
python -I -S scripts/check_gemini_guarded.py --evaluate --pace-seconds 6
```

`--probe` sends one fixed rule question through the assistant and checks its
citation. The full run scores all three prompt versions. Each invocation stores
its report and any evaluation journals in a fresh private `data/verification/`
directory. The runner takes a consistent copy of the fictional fixture before
loading credentials. Use `--database` for a synthetic SQLite fixture at another
location. Publish the scored summary only after inspecting the completed run.

After a transport interruption, pass `--evaluate --resume --output-dir` with
the same private run directory and fixture path. The runner compares the model,
fixture, code and retrieved documents before continuing. Rejected SQL remains
in the scored results.
