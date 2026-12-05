"""Small capture-only Lambda; transformations run in the nightly workflow."""

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def _clients():
    import boto3

    return boto3.client("s3"), boto3.client("sns"), boto3.client("ssm")


def capture_permitted(now=None):
    """Return whether current private evidence authorizes a live capture."""
    if os.environ.get("DATA_USE_ACKNOWLEDGED") != "true":
        return False
    if re.fullmatch(r"[0-9a-f]{64}", os.environ.get("DATA_USE_EVIDENCE_SHA256", "")) is None:
        return False

    valid_until = os.environ.get("DATA_USE_VALID_UNTIL", "")
    try:
        expiry = datetime.fromisoformat(valid_until.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return False
    if expiry.tzinfo is None or expiry.utcoffset() is None:
        return False

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        return False
    return expiry.astimezone(timezone.utc) > current.astimezone(timezone.utc)


def _download(url):
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "NAVGuard/0.1 (personal research)"})
            with urlopen(request, timeout=30) as response:
                body = response.read(20 * 1024 * 1024 + 1)
                if not body or len(body) > 20 * 1024 * 1024:
                    raise ValueError("Empty or oversized source file")
                return body, response.status
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Retries exhausted")


def handler(event, context):
    if event.get("job") == "healthcheck":
        return {
            "status": "ready",
            "configuration_complete": all(
                os.getenv(key) for key in ("RAW_BUCKET", "ALERT_TOPIC", "SOURCE_PARAMETER")
            ),
            "capture_permitted": capture_permitted(),
        }
    if event.get("job") != "heartbeat" and not capture_permitted():
        raise ValueError("Live capture requires valid data-use permission evidence")
    s3, sns, ssm = _clients()
    bucket, topic = os.environ["RAW_BUCKET"], os.environ["ALERT_TOPIC"]
    if event.get("job") == "heartbeat":
        try:
            state = json.loads(s3.get_object(Bucket=bucket, Key="state/heartbeat.json")["Body"].read())
            age = (
                datetime.now(timezone.utc) - datetime.fromisoformat(state["fetched_at"])
            ).total_seconds() / 3600
            healthy = 0 <= age <= 26
        except s3.exceptions.NoSuchKey:
            healthy, age = False, None
        if not healthy:
            sns.publish(
                TopicArn=topic,
                Subject="NAVGuard heartbeat overdue",
                Message=json.dumps({"age_hours": age, "sla_hours": 26}),
            )
        return {"healthy": healthy, "age_hours": age}
    try:
        url = ssm.get_parameter(Name=os.environ["SOURCE_PARAMETER"])["Parameter"]["Value"]
        if not url.startswith("https://portal.amfiindia.com/"):
            raise ValueError("Unapproved capture endpoint")
        body, status = _download(url)
        at = datetime.now(timezone.utc)
        run_id = context.aws_request_id
        key = f"raw/amfi/navall/dt={at.date()}/{run_id}.txt"
        lines = body.decode("utf-8-sig", errors="replace").splitlines()
        metadata = {
            "run_id": run_id,
            "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body),
            "http_status": status,
            "fetched_at": at.isoformat(),
            "fetched_at_ist": at.astimezone(ZoneInfo("Asia/Kolkata")).isoformat(),
            "line_count": len(lines),
            "header_line": next((line for line in lines if ";" in line), None),
            "source_kind": "live",
            "trigger_kind": "scheduled" if event.get("scheduled") else "manual",
            "url": url,
            "raw_path": key,
        }
        s3.put_object(Bucket=bucket, Key=key, Body=body, ContentType="text/plain", IfNoneMatch="*")
        s3.put_object(
            Bucket=bucket,
            Key=key.removesuffix(".txt") + ".json",
            Body=json.dumps(metadata).encode(),
            ContentType="application/json",
            IfNoneMatch="*",
        )
        return {"run_id": run_id, "key": key, "bytes": len(body), "sha256": metadata["sha256"]}
    except Exception as exc:
        failed_at = datetime.now(timezone.utc)
        failure = {
            "run_id": context.aws_request_id,
            "status": "capture_failed",
            "source_kind": "live",
            "trigger_kind": "scheduled" if event.get("scheduled") else "manual",
            "fetched_at": failed_at.isoformat(),
            "error_type": type(exc).__name__,
        }
        try:
            s3.put_object(
                Bucket=bucket,
                Key=f"raw/amfi/navall/dt={failed_at.date()}/{context.aws_request_id}.failure.json",
                Body=json.dumps(failure).encode(),
                ContentType="application/json",
                IfNoneMatch="*",
            )
        except Exception:
            # CloudWatch and SNS remain the evidence when S3 itself is unavailable.
            pass
        sns.publish(
            TopicArn=topic,
            Subject="NAVGuard capture failed",
            Message=f"Capture failed ({type(exc).__name__}). Inspect CloudWatch logs; raw data remains private.",
        )
        raise
