"""Offline validation of explicit live-data activation settings."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from datetime import datetime, timezone

_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")

# This deliberately accepts the DNS-compatible S3 naming subset used by the
# deployment. It excludes periods and reserved suffixes for broad TLS/tooling compatibility.
_BUCKET_RE = re.compile(
    r"(?!xn--)(?!sthree-)(?!.*(?:-s3alias|--ol-s3|--x-s3|--table-s3)\Z)"
    r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]\Z"
)
_ROLE_ARN_RE = re.compile(
    r"arn:(?:aws|aws-us-gov|aws-cn):iam::[0-9]{12}:role/"
    r"[A-Za-z0-9+=,.@_-]+(?:/[A-Za-z0-9+=,.@_-]+)*\Z"
)
_TOPIC_ARN_RE = re.compile(
    r"arn:(?:aws|aws-us-gov|aws-cn):sns:[a-z0-9-]+:[0-9]{12}:"
    r"(?P<name>[A-Za-z0-9_-]+(?:\.fifo)?)\Z"
)


def _value(settings: Mapping[str, str], name: str) -> str:
    value = settings.get(name, "")
    return value.strip() if isinstance(value, str) else ""


def _permission_expiry_is_valid(value: str, now: datetime) -> bool:
    if not value:
        return False
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        expiry = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    if expiry.tzinfo is None or expiry.utcoffset() is None:
        return False
    return expiry.astimezone(timezone.utc) > now.astimezone(timezone.utc)


def _valid_bucket_name(value: str) -> bool:
    return bool(_BUCKET_RE.fullmatch(value))


def _valid_alert_topic_arn(value: str) -> bool:
    match = _TOPIC_ARN_RE.fullmatch(value)
    return bool(match and len(match.group("name")) <= 256)


def evaluate_live_configuration(
    settings: Mapping[str, str] | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, object]:
    """Return readiness and named boolean checks without returning config values.

    This is a local syntax and evidence-metadata preflight only. It does not
    verify the permission document itself, call AWS, or enable capture.
    """
    environment = os.environ if settings is None else settings
    instant = datetime.now(timezone.utc) if now is None else now
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    raw_bucket = _value(environment, "RAW_BUCKET")
    curated_bucket = _value(environment, "CURATED_BUCKET")
    checks = {
        "data_use_acknowledged": _value(environment, "NAVGUARD_DATA_USE_ACKNOWLEDGED").lower() == "true",
        "permission_evidence_sha256": bool(
            _SHA256_RE.fullmatch(_value(environment, "NAVGUARD_DATA_USE_EVIDENCE_SHA256"))
        ),
        "permission_expiry_valid": _permission_expiry_is_valid(
            _value(environment, "NAVGUARD_DATA_USE_VALID_UNTIL"), instant
        ),
        "raw_bucket": _valid_bucket_name(raw_bucket),
        "curated_bucket": _valid_bucket_name(curated_bucket),
        "buckets_distinct": (
            _valid_bucket_name(raw_bucket)
            and _valid_bucket_name(curated_bucket)
            and raw_bucket != curated_bucket
        ),
        "runtime_role_arn": bool(_ROLE_ARN_RE.fullmatch(_value(environment, "NAVGUARD_RUNTIME_ROLE"))),
        "alert_topic_arn": _valid_alert_topic_arn(_value(environment, "NAVGUARD_ALERT_TOPIC")),
    }
    return {"ready": all(checks.values()), "checks": checks}
