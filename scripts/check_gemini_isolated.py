"""Check Gemini using Python -I -S: no site packages or startup hooks."""

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

if not sys.flags.isolated or not sys.flags.no_site:
    raise SystemExit("Run this check with Python -I -S so startup hooks are disabled")

root = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, root / "src/navguard" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


credentials = load_module("private_credentials", "credentials.py")
transport = load_module("private_transport", "gemini.py")
credentials.load_windows_gemini(root)
key = os.environ.get("GEMINI_API_KEY")
if not key:
    raise SystemExit("No locally saved Gemini key is configured")
model = transport.resolve_model(key, root)
report = {"checked_at": datetime.now(timezone.utc).isoformat(), "model": model, "isolated_runtime": True}
try:
    result = transport.request_json(
        f"/models/{model}:generateContent",
        key,
        {"contents": [{"parts": [{"text": 'Return one JSON object: {"ready":true}'}]}],
         "generationConfig": {"maxOutputTokens": 1024, "responseMimeType": "application/json"}},
    )
    parts = result.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    answer = json.loads("".join(part.get("text", "") for part in parts if not part.get("thought")))
    report["endpoint_ok"] = isinstance(answer, dict) and answer.get("ready") is True
except (ValueError, KeyError, IndexError) as exc:
    report.update(endpoint_ok=False, error=str(exc)[:300])
finally:
    key = None
    os.environ.pop("GEMINI_API_KEY", None)
path = root / "data/private/gemini-connectivity.json"
path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, indent=2))
raise SystemExit(0 if report["endpoint_ok"] else 1)
