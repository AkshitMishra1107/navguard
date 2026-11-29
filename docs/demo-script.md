# Three-minute demo script

A three-minute narrated CLI walkthrough is available at
`output/video/NAVGuard_CLI_Demo.mp4`, with captions, an SRT and narration text.
The matching nine-page review PDF is at
`output/pdf/NAVGuard_Demonstration_Review.pdf`. Both use the recorded synthetic
evidence in `docs/media/demo-evidence.json`. The video is rendered from actual
command responses; it is not a browser or Power BI screen recording. Narration
uses an installed Windows voice without a speech API or microphone recording.

The separate native screen-recording plan below still requires browser and
Power BI validation. Keep the synthetic banner visible when recording it.

| Time | Screen / action | Narration |
|---|---|---|
| 0:00–0:20 | Overview and evidence coverage | “A NAV is useful only when you can explain why you trust it. This demonstration uses fictional data.” |
| 0:20–0:40 | Source health and line accounting | “Every nonblank line is a header, heading, parsed row or explained reject. Raw bytes and hashes survive replay.” |
| 0:40–1:00 | Rule library; filter R-STR-03 | “A new category clears fund-house context. Missing context is quarantined instead of silently mislabeling a scheme.” |
| 1:00–1:25 | Incident log; show a duplicate/negative NAV drill | “A failure opens one incident, repeats update it, and three consecutive measured passes verify recovery.” |
| 1:25–1:45 | Fund explorer; switch 30 days to 1 year | “Return and risk have a trust overlay. A short history never becomes an invented one-year result.” |
| 1:45–2:05 | Contract, glossary and lineage | “The contract and source mapping explain what changed and what it affects.” |
| 2:05–2:30 | CLI ask R-ACC-01; ask for deletion; query open incidents | “The assistant cites governance sources and queries only isolated read-only marts. It refuses writes and advice.” |
| 2:30–2:45 | Evaluation report and failures | “This is the measured local baseline. Gemini evaluation is separate and will retain its failures.” |
| 2:45–3:00 | Progress/evidence ledger and architecture | “The local path survives account expiry. Cloud deployment and live reliability are claimed only after verification.” |

Before recording: refresh analytics and catalog, choose a readable viewport,
hide terminal secrets, verify every linked page, and record audio at a steady
pace. Link the final video only after it exists.

## Rebuild the recorded CLI assets

Optional Python presentation dependencies are declared in `.[presentation]`.
FFmpeg, FFprobe and Poppler must also be available. No network access or keys
are needed when these tools are already installed.

```powershell
python scripts/record_demo_evidence.py
python scripts/build_demo_assets.py
# Inspect all nine rendered PDF pages in .work/media/frames before continuing.
.\scripts\render-narration.ps1
python scripts/build_demo_assets.py --video --reviewed
```

Windows narration is optional; absent WAV files produce a captioned video.
The builder checks the PDF, evidence and frame hashes before encoding, then
verifies the duration, 1280x720 resolution and complete media decoding.
