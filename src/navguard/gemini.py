"""Private Gemini REST calls with bounded retries and no credential logging."""

from __future__ import annotations

import json
import os
import random
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://generativelanguage.googleapis.com/v1beta"
TRANSIENT = {408, 429, 500, 502, 503, 504}


class GeminiTransportError(ValueError):
    """The service returned an HTTP error or the connection could not be made."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the credential header to another location.
        return None


def request_json(path: str, key: str, body: dict | None = None) -> dict:
    request = Request(
        API + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        method="GET" if body is None else "POST",
        headers={"x-goog-api-key": key, "Content-Type": "application/json", "User-Agent": "NAVGuard/0.1"},
    )
    opener = build_opener(NoRedirect())
    for attempt in range(3):
        delay = 2 ** attempt + random.uniform(0, 0.5)
        try:
            with opener.open(request, timeout=35) as response:
                result = json.load(response)
            if not isinstance(result, dict):
                raise ValueError("Gemini returned an invalid response object")
            return result
        except HTTPError as exc:
            code = exc.code
            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            exc.close()
            if code not in TRANSIENT or attempt == 2:
                count = attempt + 1
                noun = "attempt" if count == 1 else "attempts"
                raise GeminiTransportError(f"Gemini API returned HTTP {code} after {count} {noun}") from None
            if retry_after.isdigit():
                delay = min(max(delay, int(retry_after)), 20)
        except OSError as exc:
            cause = exc.reason if isinstance(exc, URLError) else exc
            if attempt == 2 or isinstance(cause, PermissionError):
                kind = type(cause).__name__ if isinstance(cause, OSError) else "transport error"
                code = getattr(cause, "winerror", None) or getattr(cause, "errno", None)
                if isinstance(code, int):
                    kind += f" {code}"
                raise GeminiTransportError(f"Gemini connection failed ({kind})") from None
        time.sleep(delay)
    raise AssertionError("Unreachable retry state")


def resolve_model(key: str, root: Path) -> str:
    configured = os.getenv("GEMINI_MODEL")
    if configured:
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", configured):
            raise ValueError("Invalid model identifier")
        return configured
    available = []
    token = None
    for _ in range(10):
        params = {"pageSize": 1000}
        if token:
            params["pageToken"] = token
        result = request_json("/models?" + urlencode(params), key)
        for model in result.get("models", []):
            match = re.fullmatch(r"models/(gemini-(\d+(?:\.\d+)*)-flash)(?:-\d{3})?", model.get("name", ""))
            if match and "generateContent" in model.get("supportedGenerationMethods", []):
                available.append((tuple(map(int, match[2].split("."))), model["name"].removeprefix("models/")))
        token = result.get("nextPageToken")
        if not token:
            break
    if not available:
        raise ValueError("No stable Flash model is listed for this key; choose an available GEMINI_MODEL in AI Studio")
    selected = max(available)[1]
    os.environ["GEMINI_MODEL"] = selected
    # This metadata contains no credential. Failure to cache does not discard a key.
    settings = root / "data/private/gemini-settings.json"
    try:
        settings.parent.mkdir(parents=True, exist_ok=True)
        metadata = json.loads(settings.read_text(encoding="utf-8-sig")) if settings.exists() else {}
        metadata["model"] = selected
        settings.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError):
        pass
    return selected
