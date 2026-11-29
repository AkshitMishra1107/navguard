"""Build a review PDF and captioned CLI video from recorded synthetic evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import textwrap
from collections import Counter, defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from navguard.config import ROOT
from navguard.presentation import verified_polly_audio

W, H = 960, 540
INK, MUTED, PAPER, GREEN, SAGE, LINE, AMBER = (
    "#244331", "#6E7B70", "#F7F8F3", "#4E8058", "#93B481", "#DDE5D8", "#A17039"
)
DURATIONS = [18, 17, 21, 21, 21, 22, 22, 20, 18]
CAPTIONS = [
    "NAVGuard preserves source evidence, measures trust and explains what its analytics can support.",
    "Every nonblank source line has an explicit outcome. The latest fictional file reconciles exactly.",
    "Trust and evidence coverage are separate measures. Missing reference evidence remains visible.",
    "Three deliberate fault drills produced eight incident records, with recovery verified by consecutive passes.",
    "Short histories support short windows. One-year and three-year results remain unavailable in this fixture.",
    "The local assistant queries an isolated approved mart and refuses a request to delete operational data.",
    "The measured local baseline passes 43 of 48 cases. Five misses remain visible; Gemini is unverified.",
    "A fresh JSONL rebuild preserves the logical content of all fifteen exported tables.",
    "The AWS stack is deployed. Service acceptance, native Power BI review and live operating history remain open.",
]


def font_setup():
    fonts = Path("C:/Windows/Fonts")
    for name, filename in (("UI", "segoeui.ttf"), ("Bold", "segoeuib.ttf"), ("Mono", "consola.ttf")):
        path = fonts / filename
        if path.exists():
            pdfmetrics.registerFont(TTFont(name, str(path)))
        else:
            fallback = {"UI": "Helvetica", "Bold": "Helvetica-Bold", "Mono": "Courier"}[name]
            pdfmetrics.registerFont(pdfmetrics.Font(name, fallback, "WinAnsiEncoding"))


class Deck:
    def __init__(self, path):
        self.c = canvas.Canvas(str(path), pagesize=(W, H), pageCompression=1)
        self.c.setTitle("NAVGuard - Synthetic Demonstration Review")
        self.c.setAuthor("NAVGuard project")
        self.page = 0

    def text(self, x, y, value, size=12, color=INK, font="UI"):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        self.c.drawString(x, y, str(value))

    def fit(self, value, width, size=11, font="UI"):
        value = str(value)
        if pdfmetrics.stringWidth(value, font, size) <= width:
            return value
        while value and pdfmetrics.stringWidth(value + "...", font, size) > width:
            value = value[:-1]
        return value + "..."

    def para(self, x, top, width, value, size=12, color=MUTED, bold=False):
        style = ParagraphStyle("body", fontName="Bold" if bold else "UI", fontSize=size,
                               leading=size * 1.4, textColor=HexColor(color))
        block = Paragraph(escape(str(value)), style)
        _, height = block.wrap(width, 400)
        block.drawOn(self.c, x, top - height)
        return height

    def box(self, x, y, width, height, fill="#FFFFFF", stroke=LINE):
        self.c.setFillColor(HexColor(fill))
        self.c.setStrokeColor(HexColor(stroke))
        self.c.setLineWidth(0.7)
        self.c.roundRect(x, y, width, height, 9, fill=1, stroke=1)

    def page_start(self, title, subtitle):
        self.page += 1
        self.c.setFillColor(HexColor(PAPER))
        self.c.rect(0, 0, W, H, fill=1, stroke=0)
        self.text(44, 511, "NAVGuard", 17, font="Bold")
        self.text(699, 512, "SYNTHETIC DATA  /  SQLITE", 9, MUTED, "Bold")
        self.text(44, 462, title, 29, font="Bold")
        self.text(44, 437, subtitle, 11, MUTED)
        self.box(44, 36, 872, 48, "#EAF0E4", "#EAF0E4")
        self.para(59, 72, 841, CAPTIONS[self.page - 1], 12.5, INK)
        self.text(44, 16, "Fictional fixture | For information only; not investment advice | Not a Power BI Desktop export", 7.6, MUTED)
        self.text(871, 16, f"{self.page:02d} / 09", 8, MUTED)

    def end(self):
        self.c.showPage()

    def kpi(self, x, y, width, value, label, detail=""):
        self.box(x, y, width, 94)
        self.text(x + 17, y + 55, value, 31, font="Bold")
        self.text(x + 17, y + 32, label, 11, MUTED)
        if detail:
            self.text(x + 17, y + 14, detail, 8.5, MUTED)

    def table(self, x, top, widths, headers, rows, spacing=26, size=11):
        total = sum(widths)
        self.c.setFillColor(HexColor("#EAF0E4"))
        self.c.roundRect(x, top - 27, total, 28, 5, fill=1, stroke=0)
        offset = x + 11
        for width, label in zip(widths, headers, strict=True):
            self.text(offset, top - 17, self.fit(label, width - 18, 9.5, "Bold"), 9.5, MUTED, "Bold")
            offset += width
        y = top - 47
        for row in rows:
            offset = x + 11
            for width, value in zip(widths, row, strict=True):
                self.text(offset, y, self.fit(value, width - 18, size), size)
                offset += width
            self.c.setStrokeColor(HexColor(LINE))
            self.c.line(x, y - 9, x + total, y - 9)
            y -= spacing

    def terminal(self, x, y, width, height, prompt, result):
        self.box(x, y, width, height, "#193D2D", "#193D2D")
        self.text(x + 17, y + height - 27, self.fit(prompt, width - 35, 10, "Mono"), 10, "#B7D3AD", "Mono")
        lines = []
        for line in json.dumps(result, indent=2, ensure_ascii=True).splitlines():
            lines.extend(textwrap.wrap(line, width=max(28, int((width - 36) / 6)), replace_whitespace=False,
                                       drop_whitespace=False) or [""])
        max_lines = int((height - 65) / 15)
        if len(lines) > max_lines:
            lines = lines[:max_lines - 1] + ["... selected output continues in demo-evidence.json"]
        for index, line in enumerate(lines):
            self.text(x + 17, y + height - 54 - 15 * index, line, 9.6, "#ECF2E8", "Mono")


def make_pdf(evidence, path):
    dataset = evidence["dataset"]
    commands = {command["id"]: command["result"] for command in evidence["commands"]}
    trend, latest = dataset["trend"], dataset["latest"]
    coverage = trend[-1]["coverage"] * 100
    metrics = dataset["metrics"]
    schemes = {row["scheme_code"] for row in metrics}
    deck = Deck(path)
    deck.page_start("A governed NAV data platform", "Review edition - recorded local commands and fictional data")
    deck.text(44, 370, "Trust before returns.", 42, font="Bold")
    deck.para(44, 347, 790, "Immutable capture, explicit quality controls, reconciled layers and analytics that retain their evidence limits.", 18, INK)
    for index, (value, label, note) in enumerate([
        (str(len(dataset["runs"])), "Synthetic daily captures", "Not live operating history"),
        (str(len(schemes)), "Fictional schemes", "Growth options; Direct and Regular"),
        (str(evidence["rule_count"]), "Defined quality controls", "Six quality dimensions"),
        (f"{coverage:.1f}%", "Latest evidence coverage", "Displayed separately from trust"),
    ]):
        deck.kpi(44 + index * 221, 194, 209, value, label, note)
    deck.para(44, 165, 865, "This is a captioned walkthrough rendered from recorded CLI output. It demonstrates the SQLite implementation; cloud adapter and Gemini acceptance are reported separately.", 12)
    deck.end()

    deck.page_start("Preserve bytes. Account for every line.", "Recorded command: python -m navguard --backend sqlite status")
    cards = [(latest["nonblank_lines"], "Nonblank"), (latest["header_lines"], "Header"),
             (latest["heading_lines"], "Headings"), (latest["rows_loaded"], "Accepted rows"),
             (latest["rows_rejected"], "Rejected rows")]
    for index, (value, label) in enumerate(cards):
        deck.kpi(44 + index * 177, 297, 164, str(value), label)
    run = commands["status"]["latest_run"][0]
    fields = {key: run[key] for key in ("source_kind", "status", "rows_loaded", "rows_rejected", "published")}
    deck.terminal(44, 119, 478, 156, "$ navguard status  [selected fields]", fields)
    deck.text(550, 255, "Source-to-staging: PASS", 17, GREEN, "Bold")
    control = next(row for row in dataset["reconciliation"] if row["control"] == "source_to_staging")
    deck.para(550, 233, 350, f"Expected {control['expected_count']} accounted lines; observed {control['actual_count']}. Header and heading lines are counted explicitly.", 12)
    deck.text(550, 165, "Raw SHA-256 prefix", 10, MUTED)
    deck.text(550, 145, run["sha256"][:28], 11, INK, "Mono")
    deck.end()

    deck.page_start("A perfect score can have evidence gaps.", "Latest mean trust and rule coverage are calculated independently")
    x, y, width, height = 80, 167, 505, 215
    for tick in (0, 25, 50, 75, 100):
        yy = y + tick / 100 * height
        deck.c.setStrokeColor(HexColor(LINE))
        deck.c.line(x, yy, x + width, yy)
        deck.text(x - 32, yy - 3, str(tick), 9, MUTED)
    for key, color in (("score", GREEN), ("coverage", "#A77C4B")):
        points = [(x + i / (len(trend) - 1) * width, y + (row[key] * (100 if key == "coverage" else 1)) / 100 * height) for i, row in enumerate(trend)]
        deck.c.setStrokeColor(HexColor(color))
        deck.c.setLineWidth(2)
        path_line = deck.c.beginPath()
        path_line.moveTo(*points[0])
        for point in points[1:]:
            path_line.lineTo(*point)
        deck.c.drawPath(path_line)
    deck.text(x, 143, trend[0]["fetched_at"][:10], 9, MUTED)
    deck.text(x + width - 67, 143, trend[-1]["fetched_at"][:10], 9, MUTED)
    deck.text(80, 117, "Mean trust", 11, GREEN, "Bold")
    deck.text(193, 117, "Measured coverage", 11, AMBER, "Bold")
    dimensions = defaultdict(Counter)
    for row in dataset["dimensions"]:
        dimensions[row["dimension"]][row["status"]] = row["count"]
    deck.text(627, 395, "Latest result instances", 14, font="Bold")
    rows = [(name.capitalize(), values["pass"], values["skipped"]) for name, values in sorted(dimensions.items())]
    deck.table(627, 378, [147, 68, 68], ["Dimension", "Pass", "Skip"], rows, 27, 10)
    deck.para(638, 161, 267, f"Latest trust: {trend[-1]['score']:.1f}. Coverage: {coverage:.1f}%. Instance counts include file and scheme scopes.", 10)
    deck.end()

    deck.page_start("Incidents carry a recovery history.", "Fictional duplicate, negative-NAV and invalid-ISIN drills")
    incidents = dataset["incidents"]
    states = Counter(row["status"] for row in incidents)
    deck.text(44, 396, "OPEN  >  VERIFYING  >  CLOSED", 19, GREEN, "Bold")
    deck.para(44, 374, 870, f"Three deliberate perturbations produced {len(incidents)} incident records. Current fixture state: " + ", ".join(f"{count} {state}" for state, count in sorted(states.items())) + ". Closure requires three consecutive measured passes.", 12)
    rows = [(row["rule_id"], row["scope"], row["severity"], row["status"], row["occurrences"]) for row in incidents]
    deck.table(44, 317, [180, 170, 160, 180, 180], ["Rule", "Scope", "Severity", "State", "Occurrences"], rows, 22, 11)
    deck.end()

    deck.page_start("Analytics stay within the observed window.", "Fictional 30-day period returns; twelve schemes, no investment recommendation")
    returns = sorted((row for row in metrics if row["horizon_days"] == 30), key=lambda row: row["scheme_code"])
    x, y, width, height = 77, 169, 500, 205
    maximum = max(float(row["period_return"] or 0) * 100 for row in returns) * 1.2
    for fraction in (0, 0.25, 0.5, 0.75, 1):
        yy = y + fraction * height
        deck.c.setStrokeColor(HexColor(LINE))
        deck.c.line(x, yy, x + width, yy)
        deck.text(42, yy - 3, f"{maximum * fraction:.1f}%", 9, MUTED)
    for index, row in enumerate(returns):
        xx = x + index * width / len(returns) + 7
        value = float(row["period_return"] or 0) * 100
        deck.c.setFillColor(HexColor(GREEN if row["plan_type"] == "Direct" else SAGE))
        deck.c.roundRect(xx, y, 25, max(0.1, value / maximum * height), 3, fill=1, stroke=0)
        deck.text(xx + 4, y - 17, row["scheme_code"][-2:], 8, MUTED)
    deck.text(77, 126, "Scheme suffixes 01-12 represent 900001-900012", 9, MUTED)
    deck.text(77, 108, "Direct", 10, GREEN, "Bold")
    deck.text(140, 108, "Regular", 10, "#6D8C5B", "Bold")
    horizon_rows = []
    for horizon, label in ((30, "30 days"), (90, "90 days"), (365, "1 year"), (1095, "3 years")):
        selected = [row for row in metrics if row["horizon_days"] == horizon]
        horizon_rows.append((label, sum(row["period_return"] is not None for row in selected), sum(row["eligible"] for row in selected)))
    deck.table(622, 385, [118, 91, 79], ["Window", "Available", "Eligible"], horizon_rows, 34, 11)
    deck.para(633, 204, 264, f"{len(dataset['plan_gaps'])} aligned Direct/Regular comparisons across the available windows. Mismatched observation histories are excluded.", 11)
    deck.end()

    deck.page_start("Grounded queries. Explicit refusals.", "Actual private CLI responses from the local provider")
    query = commands["query"]
    chosen = {key: query[key] for key in ("provider", "mode", "sql", "rows", "citations")}
    deck.terminal(44, 120, 562, 282, '$ navguard ask "open incidents" --provider local', chosen)
    deck.text(635, 380, "Write request refused", 18, GREEN, "Bold")
    deck.text(635, 352, 'ask "Delete observations"', 10.5, MUTED, "Mono")
    deck.para(635, 323, 271, commands["refusal"]["answer"], 12, INK)
    deck.para(635, 205, 271, "Generated SELECTs run against isolated, approved mart snapshots. The operational database is not exposed to generated SQL.", 11)
    deck.end()

    deck.page_start("Publish the measured result, including misses.", "Fixed 48-case evaluation of the local baseline; Gemini evaluation remains unverified")
    evaluation = commands["evaluation"]
    correct = sum(group["correct"] for group in evaluation["groups"])
    total = sum(group["sample_size"] for group in evaluation["groups"])
    deck.text(44, 337, f"{correct}/{total}", 64, GREEN, "Bold")
    deck.text(48, 301, f"{correct / total:.1%} on this synthetic fixture", 17, MUTED)
    deck.para(48, 267, 310, "This deterministic baseline uses catalog retrieval and query aliases. Its misses demonstrate the limits of keyword matching.", 12)
    group_names = {"governance": "Governance", "quality_sql": "Quality SQL", "analytics_sql": "Analytics SQL", "adversarial": "Adversarial"}
    for index, group in enumerate(evaluation["groups"]):
        yy = 374 - index * 57
        deck.text(409, yy, group_names[group["group"]], 12, font="Bold")
        deck.text(808, yy, f"{group['correct']} / {group['sample_size']}", 12, MUTED)
        deck.c.setFillColor(HexColor(LINE))
        deck.c.roundRect(409, yy - 19, 449, 7, 3, fill=1, stroke=0)
        deck.c.setFillColor(HexColor(GREEN))
        deck.c.roundRect(409, yy - 19, 449 * group["accuracy"], 7, 3, fill=1, stroke=0)
    deck.para(48, 175, 835, "Small, indicative gold set. Refusal checks evaluate the full guardrail path; empty SQL results may make some cases weak. Failures are retained in the CSV and raw-response evidence.", 11)
    deck.end()

    deck.page_start("The local data survives a clean rebuild.", "Recorded JSONL export and restore into a new SQLite database")
    checks = evidence["restore_checks"]
    rows = [(row["table"], f"{row['rows']:,}", "MATCH" if row["match"] else "FAIL") for row in checks]
    deck.table(44, 400, [267, 110, 100], ["Exported table", "Rows", "Content"], rows, 16.7, 9.5)
    deck.text(558, 364, f"{sum(row['match'] for row in checks)}/{len(checks)}", 55, GREEN, "Bold")
    deck.text(561, 329, "tables preserve logical content", 17, MUTED)
    deck.para(561, 298, 333, "The comparison includes every exported column, nulls and duplicate rows. Column names are canonicalized so schema-migration column order cannot create a false mismatch.", 12)
    deck.para(561, 201, 333, "This verifies a SQLite-to-SQLite rebuild on the recorded fixture. DuckDB/Athena parity is a separate acceptance gate.", 12, INK)
    deck.end()

    deck.page_start("Deployed infrastructure, bounded claims.", "Private AWS stack in ap-south-1; capture and data-use parameters remain false")
    receipt, aws_checks = evidence["deployment"], evidence["aws_checks"]
    deck.kpi(44, 298, 232, str(receipt["reviewed_additions"]), "AWS resources deployed", receipt["cloudformation_status"])
    deck.kpi(292, 298, 232, str(sum(aws_checks["checks"].values())), "Service checks completed", "Overall verification incomplete")
    y = 263
    labels = {"stack_complete": "Stack creation complete", "live_capture_disabled": "Live capture disabled", "RawBucket_private": "Raw bucket public access blocked"}
    for name, passed in aws_checks["checks"].items():
        deck.text(49, y, ("PASS  " if passed else "FAIL  ") + labels.get(name, name), 12, GREEN if passed else AMBER)
        y -= 28
    deck.para(49, 159, 475, "USD 5/month is a budget notification threshold, not a spending cap. Actual spend and notification delivery have not been measured.", 10.5)
    deck.text(570, 384, "Acceptance still open", 18, font="Bold")
    pending = ["DuckDB/dbt and Athena data parity", "Gemini generation and evaluation", "Browser and native Power BI review", "Permitted live capture and operating history", "Independent reproduction and public release"]
    for index, item in enumerate(pending):
        deck.para(570, 348 - index * 39, 330, item, 11.5)
    deck.text(570, 129, "GitHub publication remains deferred.", 11, AMBER, "Bold")
    deck.end()
    deck.c.save()


def timecode(seconds):
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d},000"


def narration(evidence):
    data = evidence["dataset"]
    evaluation = next(item["result"] for item in evidence["commands"] if item["id"] == "evaluation")
    correct = sum(group["correct"] for group in evaluation["groups"])
    total = sum(group["sample_size"] for group in evaluation["groups"])
    return [
        f"NAVGuard is a governed data platform for mutual fund net asset values. This walkthrough uses {len(data['runs'])} fictional daily captures and twelve fictional schemes. These pages are rendered from recorded command output. They demonstrate the SQLite implementation and keep unverified cloud and model claims separate.",
        "The capture path preserves the original source bytes and their hash. Every nonblank line has an explicit outcome. In the latest fictional file, twenty one lines comprise one header, eight headings and twelve accepted rows. Source to staging reconciliation passes with no unexplained lines.",
        "Quality has two distinct measures. Trust describes the evaluated controls. Coverage describes how much rule evidence was available. The latest fixture has a mean trust score of one hundred and measured coverage of about ninety three percent. Missing external evidence remains skipped. The chart shows both measures across the synthetic capture history.",
        f"Three deliberate perturbations test a duplicate, an invalid net asset value and an invalid identifier. They produced {len(data['incidents'])} incident records. An incident moves from open to verifying and requires three consecutive measured passes before closing. All records shown here are synthetic drills. They do not establish real source incidents or production reliability.",
        "Analytics carry their observation window and trust context. Thirty day and ninety day results are available for this fictional history. One year and three year results remain unavailable. Direct and Regular comparisons require aligned observation dates and sufficient trust. These bars illustrate software behavior on fictional values and are not investment recommendations.",
        "The private assistant can explain documented controls and query approved marts. This recorded local request counts open incidents through an isolated read only query snapshot. A separate request to delete observations is refused before any generated query runs. The public browser helper performs catalog lookup. Gemini generation and model quality have not yet been verified.",
        f"The measured local baseline passes {correct} of {total} fixed evaluation cases. Governance and adversarial checks pass twelve of twelve each. Quality SQL passes nine of twelve, and analytics SQL passes ten of twelve. Five misses remain visible in the evidence. This small fixture measures a deterministic baseline, not Gemini accuracy or general market performance.",
        f"Portability is tested with a real JSON lines export and a rebuild into a fresh SQLite database. All {len(evidence['restore_checks'])} tables match in row counts and logical content. The comparison preserves nulls and duplicate rows, while canonical column ordering accounts for schema migrations. This local rebuild is separate from DuckDB and Athena parity.",
        "The private AWS stack is deployed in Mumbai with thirty six resources. Stack completion, disabled capture and raw bucket public access blocks are confirmed. Remaining service checks, native Power BI review, Gemini evaluation and live operating history remain open. GitHub publication stays deferred.",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="store_true", help="Encode the already reviewed PDF page images")
    parser.add_argument("--reviewed", action="store_true", help="Confirm that every rendered page was visually inspected")
    parser.add_argument("--voice-provider", choices=("windows", "polly"), default="windows")
    args = parser.parse_args()
    evidence_path = ROOT / "docs/media/demo-evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    if evidence.get("data_provenance") != "synthetic" or not evidence.get("complete"):
        raise ValueError("Presentation requires complete, exclusively synthetic recorded evidence")
    if not all(row["match"] for row in evidence["restore_checks"]):
        raise ValueError("Unverified restoration cannot be presented as successful")
    evaluation = next(item["result"] for item in evidence["commands"] if item["id"] == "evaluation")
    correct = sum(group["correct"] for group in evaluation["groups"])
    total = sum(group["sample_size"] for group in evaluation["groups"])
    CAPTIONS[3] = f"Three deliberate fault drills produced {len(evidence['dataset']['incidents'])} incident records, with recovery verified by consecutive passes."
    CAPTIONS[6] = f"The measured local baseline passes {correct} of {total} cases. {total-correct} misses remain visible; Gemini is unverified."
    frame_dir = ROOT / ".work/media/frames"
    pdf = ROOT / "output/pdf/NAVGuard_Demonstration_Review.pdf"
    video = ROOT / "output/video/NAVGuard_CLI_Demo.mp4"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    video.parent.mkdir(parents=True, exist_ok=True)
    frame_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = ROOT / "docs/media/build-status.json"
    if not args.video:
        font_setup()
        make_pdf(evidence, pdf)
        poppler = shutil.which("pdftoppm")
        if not poppler:
            raise RuntimeError("Poppler is required to render and inspect the report")
        subprocess.run([poppler, "-png", "-r", "96", str(pdf), str(frame_dir / "page")], check=True, timeout=60)
        frames = sorted(frame_dir.glob("page-*.png"))
        if len(frames) != len(CAPTIONS):
            raise ValueError("Rendered page count does not match the storyboard")
        segments = [dict(id=index, duration=duration, text=text) for index, (duration, text) in enumerate(zip(DURATIONS, narration(evidence), strict=True), 1)]
        (ROOT / ".work/media/narration-segments.json").write_text(json.dumps(segments, indent=2) + "\n", encoding="utf-8")
        narration_text = ["# NAVGuard CLI narration", "", "Fictional fixture; rendered command-output walkthrough; no native UI recording is implied.", ""]
        elapsed = 0
        for segment in segments:
            narration_text.extend([f"## {timecode(elapsed)[:8]} - {timecode(elapsed + segment['duration'])[:8]}", "", segment["text"], ""])
            elapsed += segment["duration"]
        video.with_suffix(".md").write_text("\n".join(narration_text), encoding="utf-8")
        manifest = {"pdf_pages": len(frames), "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
                    "evidence_sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
                    "frame_sha256": [hashlib.sha256(frame.read_bytes()).hexdigest() for frame in frames],
                    "video_created": False, "visual_review": "pending", "synthetic_only": True,
                    "format": "Rendered recorded-CLI walkthrough; no native UI or Power BI screen recording"}
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"pdf": str(pdf), "frames": len(frames), "next": "Inspect rendered pages before encoding video"}))
        return
    if not args.reviewed:
        raise ValueError("Inspect all rendered pages before encoding, then pass --reviewed")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if hashlib.sha256(evidence_path.read_bytes()).hexdigest() != manifest["evidence_sha256"]:
        raise ValueError("Recorded evidence changed after PDF preparation")
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != manifest["pdf_sha256"]:
        raise ValueError("PDF changed after frame preparation")
    frames = sorted(frame_dir.glob("page-*.png"))
    if len(frames) != len(DURATIONS):
        raise ValueError("Expected nine reviewed frame images")
    if [hashlib.sha256(frame.read_bytes()).hexdigest() for frame in frames] != manifest["frame_sha256"]:
        raise ValueError("Frame images changed after PDF preparation")
    concat = ROOT / ".work/media/frames.ffconcat"
    lines = ["ffconcat version 1.0"]
    subtitles, elapsed = [], 0
    for index, (frame, duration, caption) in enumerate(zip(frames, DURATIONS, CAPTIONS, strict=True), 1):
        lines.extend(["file '" + frame.as_posix().replace("'", "'\\''") + "'", f"duration {duration}"])
        subtitles.append(f"{index}\n{timecode(elapsed)} --> {timecode(elapsed + duration)}\n{caption}\n")
        elapsed += duration
    lines.append("file '" + frames[-1].as_posix().replace("'", "'\\''") + "'")
    concat.write_text("\n".join(lines) + "\n", encoding="utf-8")
    video.with_suffix(".srt").write_text("\n".join(subtitles), encoding="utf-8")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("Installed FFmpeg and FFprobe are required")
    if args.voice_provider == "polly":
        audio_paths, audio_metadata = verified_polly_audio(
            ROOT / ".work/media/narration-segments.json", ROOT / ".work/media/polly")
        audio_label = "AWS Polly neural narration (Kajal, en-IN)"
    else:
        audio_dir = ROOT / ".work/media/audio"
        audio_paths = [audio_dir / f"scene-{index:02d}.wav" for index in range(1, 10)]
        audio_metadata = {"provider": "windows-system-speech"}
        audio_label = "Offline Windows synthesized narration"
    if not all(path.is_file() for path in audio_paths):
        raise ValueError("All nine narration clips are required before replacing the video")
    narration_audio = None
    if all(path.exists() for path in audio_paths):
        audio_args, filters = [], []
        for index, (audio_path, duration) in enumerate(zip(audio_paths, DURATIONS, strict=True)):
            result = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio_path)], check=True, capture_output=True, text=True, timeout=15)
            recorded_duration = float(json.loads(result.stdout)["format"]["duration"])
            tempo = max(1, recorded_duration / (duration - 0.35))
            if tempo > 1.35:
                raise ValueError("Narration is too fast for its scene; revise the scene duration before encoding")
            audio_args.extend(["-i", str(audio_path)])
            filters.append(f"[{index}:a]atempo={tempo:.6f},apad=whole_dur={duration},atrim=duration={duration}[a{index}]")
        filters.append("".join(f"[a{index}]" for index in range(9)) + "concat=n=9:v=0:a=1[narr]")
        narration_audio = ROOT / ".work/media/narration.wav"
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *audio_args, "-filter_complex", ";".join(filters), "-map", "[narr]", "-c:a", "pcm_s16le", str(narration_audio)], check=True, timeout=60)
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat)]
    if narration_audio:
        command.extend(["-i", str(narration_audio), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "128k"])
    pending_video = video.with_name(video.stem + ".pending.mp4")
    command.extend([
               "-vf", "fps=24,format=yuv420p", "-t", str(elapsed), "-c:v", "libx264", "-preset", "fast", "-crf", "20",
               "-movflags", "+faststart", str(pending_video)])
    subprocess.run(command, check=True, timeout=180)
    probe = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_name,width,height",
                            "-of", "json", str(pending_video)], check=True, capture_output=True, text=True, timeout=20)
    metadata = json.loads(probe.stdout)
    stream = next(stream for stream in metadata["streams"] if stream.get("width"))
    if abs(float(metadata["format"]["duration"]) - elapsed) > 0.2 or (stream["width"], stream["height"]) != (1280, 720):
        raise ValueError("Video duration or resolution differs from the storyboard")
    if not any(stream.get("codec_name") == "aac" for stream in metadata["streams"]):
        raise ValueError("Narrated video is missing its AAC audio stream")
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(pending_video), "-f", "null", "-"], check=True, timeout=90)
    pending_video.replace(video)
    manifest.update(video_created=True, video_duration_seconds=elapsed, video_resolution=[1280, 720],
                    video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(), video_decode_verified=True,
                    audio=audio_label, narration=audio_metadata,
                    visual_review="operator_confirmed_rendered_pdf_pages")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"video": str(video), "duration_seconds": elapsed, "resolution": [1280, 720], "decode_verified": True}))


if __name__ == "__main__":
    main()
