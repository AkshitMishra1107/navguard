# Recorded demonstration evidence

`demo-evidence.json` preserves the actual JSON responses of nine local CLI
commands on an exclusively fictional SQLite fixture. The `argv` arrays retain
executed arguments with workspace paths normalized. Short command labels in
this captured edition are for presentation. Raw stdout hashes are retained.

The record also contains fixture-derived metrics, incident states and the
15-table JSONL rebuild comparison. Column-name canonicalization makes logical
content comparison independent of physical column order after migrations.
Nulls and duplicate rows remain part of the comparison.

`build-status.json` ties the PDF, page images and MP4 to their source hashes.
The PDF has nine landscape pages. The video is a 180-second, 1280x720 H.264/AAC
walkthrough with offline Windows narration, burned-in captions and an SRT.
Audio was checked for a non-silent signal and the whole MP4 was decoded without
errors. Page images were visually inspected before encoding. Scene timing caps
narration acceleration to keep it readable and listenable.

AWS Polly support is now implemented with Kajal's neural Indian English voice
in ap-south-1. The service confirmed that voice and returned one valid
24 kHz MP3 (302 requested characters, 18.744 seconds). Automatic approval
review then interrupted generation because it reported unrelated telemetry to
`dc.services.visualstudio.com` with an unknown payload. Eight clips remain
uncreated; the released video continues to use the verified Windows narration.
`polly-receipt.json` records this partial result, not a completed voice swap.

For an execution session where that external-action block has been resolved,
`scripts/render_polly.py` generates the nine clips through the named AWS CLI
profile. It reuses existing clips only when their hashes and the storyboard
match. `scripts/build_demo_assets.py --video --reviewed --voice-provider polly`
requires a complete matching set, checks the audio hashes and bounds playback
speed. Encoding and a full decode check finish before the previous video is
replaced. An incomplete Polly set was tested and correctly rejected without
changing the released video. No additional rejected network run was attempted.

Outputs are in `output/pdf` and `output/video`. These are rendered command-output
assets. They do not establish native Power BI opening, native PDF export,
browser interaction, Gemini accuracy or DuckDB/Athena parity. Those gates stay
explicit in `docs/PROGRESS.md`.
