"""Byte-preserving capture with bounded retries and atomic private writes."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from navguard.config import contract

MAX_BYTES = 20 * 1024 * 1024


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def capture_bytes(
    body: bytes,
    root: Path,
    *,
    fetched_at: datetime | None = None,
    source_kind: str = "synthetic",
    url: str = "synthetic://navguard",
    status: int = 200,
    trigger_kind: str = "manual",
) -> dict:
    fetched = fetched_at or utcnow()
    if fetched.tzinfo is None:
        raise ValueError("fetched_at must have a timezone")
    run_id = uuid.uuid4().hex
    relative = Path("raw/amfi/navall") / f"dt={fetched.date()}" / f"{run_id}.txt"
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as handle:
        handle.write(body)
    lines = body.decode("utf-8-sig", errors="replace").splitlines()
    metadata = {
        "run_id": run_id,
        "sha256": hashlib.sha256(body).hexdigest(),
        "bytes": len(body),
        "http_status": status,
        "fetched_at": fetched.astimezone(timezone.utc).isoformat(),
        "fetched_at_ist": fetched.astimezone(ZoneInfo("Asia/Kolkata")).isoformat(),
        "line_count": len(lines),
        "header_line": next((s for s in lines if ";" in s), None),
        "source_kind": source_kind,
        "url": url,
        "raw_path": str(target.resolve()),
        "trigger_kind": trigger_kind,
    }
    with target.with_suffix(".json").open("x", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)
    return metadata


def fetch(url: str | None = None, retries: int = 2, timeout: int = 30) -> tuple[bytes, int]:
    url = url or contract()["source"]
    if urlparse(url).scheme != "https":
        raise ValueError("Only HTTPS source URLs are supported")
    for attempt in range(retries + 1):
        try:
            request = Request(
                url, headers={"User-Agent": "NAVGuard/0.1 (personal research; one daily fetch)"}
            )
            with urlopen(request, timeout=timeout) as response:
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES or not body:
                    raise ValueError("Source response empty or above 20 MiB limit")
                return body, response.status
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == retries:
                raise
        except (URLError, TimeoutError):
            if attempt == retries:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Source retries exhausted")
