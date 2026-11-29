"""Render the reviewed fictional storyboard with the user's AWS Polly profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="navguard")
    parser.add_argument("--region", default="ap-south-1")
    args = parser.parse_args()
    aws = shutil.which("aws")
    if not aws:
        raise RuntimeError("AWS CLI is required")
    storyboard = ROOT / ".work/media/narration-segments.json"
    evidence = json.loads((ROOT / "docs/media/demo-evidence.json").read_text(encoding="utf-8"))
    if evidence.get("data_provenance") != "synthetic" or not evidence.get("complete"):
        raise ValueError("Only the completed fictional walkthrough may be narrated")
    segments = json.loads(storyboard.read_text(encoding="utf-8"))
    if [item["id"] for item in segments] != list(range(1, 10)):
        raise ValueError("Expected the reviewed nine-scene storyboard")
    base = [aws, "--profile", args.profile, "--region", args.region,
            "--cli-connect-timeout", "10", "--cli-read-timeout", "30", "--no-cli-pager"]

    def call(arguments):
        result = subprocess.run(base + arguments, capture_output=True, text=True, timeout=50)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "AWS CLI failed")
        return json.loads(result.stdout)

    voices = call(["polly", "describe-voices", "--language-code", "en-IN", "--engine", "neural",
                   "--output", "json"])
    if not any(voice["Id"] == "Kajal" and "neural" in voice["SupportedEngines"]
               for voice in voices["Voices"]):
        raise RuntimeError("Kajal neural voice is not available in the selected region")
    directory = ROOT / ".work/media/polly"
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "manifest.json"
    manifest = {"provider": "aws-polly", "voice": "Kajal", "engine": "neural",
                "language": "en-IN", "region": args.region, "sample_rate": 24000,
                "storyboard_sha256": hashlib.sha256(storyboard.read_bytes()).hexdigest(),
                "complete": False, "clips": []}
    cached = {}
    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        identity = ("provider", "voice", "engine", "language", "region", "sample_rate", "storyboard_sha256")
        if all(previous.get(key) == manifest[key] for key in identity):
            cached = {clip["id"]: clip for clip in previous.get("clips", [])}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for item in segments:
        text_path = directory / f"scene-{item['id']:02d}.txt"
        text_path.write_text(item["text"], encoding="utf-8")
        audio_path = directory / f"scene-{item['id']:02d}.mp3"
        prior = cached.get(item["id"])
        if (prior and prior["file"] == audio_path.name and audio_path.is_file()
                and hashlib.sha256(audio_path.read_bytes()).hexdigest() == prior["sha256"]):
            manifest["clips"].append(prior)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"scene": item["id"], "voice": "Kajal", "reused_verified_clip": True}), flush=True)
            continue
        receipt = call(["polly", "synthesize-speech", "--engine", "neural", "--voice-id", "Kajal",
                        "--language-code", "en-IN", "--output-format", "mp3", "--sample-rate", "24000",
                        "--text", "file://" + str(text_path), "--output", "json", str(audio_path)])
        if not audio_path.is_file() or audio_path.stat().st_size < 100:
            raise RuntimeError("Polly did not produce a complete audio file")
        manifest["clips"].append({"id": item["id"], "file": audio_path.name,
                                  "sha256": hashlib.sha256(audio_path.read_bytes()).hexdigest(),
                                  "request_characters": receipt["RequestCharacters"]})
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"scene": item["id"], "voice": "Kajal", "created": True}), flush=True)
    manifest["complete"] = True
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    public = {key: value for key, value in manifest.items() if key != "clips"}
    public.update(scenes=len(manifest["clips"]),
                  request_characters=sum(clip["request_characters"] for clip in manifest["clips"]),
                  clip_sha256=[clip["sha256"] for clip in manifest["clips"]])
    (ROOT / "docs/media/polly-receipt.json").write_text(json.dumps(public, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
