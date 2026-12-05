"""In-memory placeholder tests; no test creates permission evidence or enables capture."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from navguard.operations import evaluate_live_configuration

_spec = spec_from_file_location("check_live_configuration", Path(__file__).resolve().parents[1] / "scripts/check_live_configuration.py")
checker = module_from_spec(_spec)
_spec.loader.exec_module(checker)
main = checker.main

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def valid_environment():
    return {
        "NAVGUARD_DATA_USE_ACKNOWLEDGED": "true",
        "NAVGUARD_DATA_USE_EVIDENCE_SHA256": "a" * 64,
        "NAVGUARD_DATA_USE_VALID_UNTIL": "2027-01-01T00:00:00Z",
        "RAW_BUCKET": "navguard-raw-prod-123456",
        "CURATED_BUCKET": "navguard-curated-prod-123456",
        "NAVGUARD_RUNTIME_ROLE": "arn:aws:iam::123456789012:role/navguard-capture-runtime",
        "NAVGUARD_ALERT_TOPIC": "arn:aws:sns:ap-south-1:123456789012:navguard-alerts",
    }


class LiveConfigurationTests(unittest.TestCase):
    def test_missing_values_are_not_ready_and_output_contains_only_check_names(self):
        result = evaluate_live_configuration({}, now=NOW)

        self.assertFalse(result["ready"])
        self.assertTrue(all(value is False for value in result["checks"].values()))
        serialized = json.dumps(result)
        for secret_name in (
            "NAVGUARD_DATA_USE_EVIDENCE_SHA256",
            "RAW_BUCKET",
            "NAVGUARD_RUNTIME_ROLE",
            "NAVGUARD_ALERT_TOPIC",
        ):
            self.assertNotIn(secret_name, serialized)

    def test_valid_explicit_permission_and_resource_settings_are_ready(self):
        result = evaluate_live_configuration(valid_environment(), now=NOW)

        self.assertTrue(result["ready"])
        self.assertTrue(all(result["checks"].values()))

    def test_bad_ack_hash_naive_or_expired_permission_and_invalid_resources_fail(self):
        environment = valid_environment()
        environment.update(
            {
                "NAVGUARD_DATA_USE_ACKNOWLEDGED": "yes",
                "NAVGUARD_DATA_USE_EVIDENCE_SHA256": "A" * 64,
                "NAVGUARD_DATA_USE_VALID_UNTIL": "2026-12-05T00:00:00",
                "RAW_BUCKET": "Bad_Bucket",
                "CURATED_BUCKET": "Bad_Bucket",
                "NAVGUARD_RUNTIME_ROLE": "not-an-arn",
                "NAVGUARD_ALERT_TOPIC": "arn:aws:sns:bad",
            }
        )

        result = evaluate_live_configuration(environment, now=NOW)

        self.assertFalse(result["ready"])
        checks = result["checks"]
        for name in (
            "data_use_acknowledged",
            "permission_evidence_sha256",
            "permission_expiry_valid",
            "raw_bucket",
            "curated_bucket",
            "buckets_distinct",
            "runtime_role_arn",
            "alert_topic_arn",
        ):
            self.assertFalse(checks[name], name)

        environment["NAVGUARD_DATA_USE_VALID_UNTIL"] = "2026-12-04T11:59:59Z"
        expired = evaluate_live_configuration(environment, now=NOW)
        self.assertFalse(expired["checks"]["permission_expiry_valid"])

    def test_output_receipt_contains_boolean_checks_and_never_environment_values(self):
        environment = {
            "NAVGUARD_DATA_USE_ACKNOWLEDGED": "false",
            "NAVGUARD_DATA_USE_EVIDENCE_SHA256": "not-a-permission-proof",
            "NAVGUARD_DATA_USE_VALID_UNTIL": "not-a-date",
            "RAW_BUCKET": "placeholder-raw",
            "CURATED_BUCKET": "placeholder-curated",
            "NAVGUARD_RUNTIME_ROLE": "not-an-arn",
            "NAVGUARD_ALERT_TOPIC": "not-an-arn",
        }
        private_root = Path(__file__).resolve().parents[1] / ".work"
        private_root.mkdir(exist_ok=True)

        with tempfile.TemporaryDirectory(dir=private_root) as directory:
            receipt = Path(directory) / "preflight.json"
            stdout = io.StringIO()
            with patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(stdout):
                status = main(["--output", str(receipt)])

            self.assertEqual(status, 1)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertFalse(payload["ready"])
            self.assertTrue(all(type(value) is bool for value in payload["checks"].values()))
            receipt_text = receipt.read_text(encoding="utf-8")
            stdout_text = stdout.getvalue()
            for setting_value in environment.values():
                if setting_value.lower() in {"true", "false"}:
                    continue  # These strings necessarily match the boolean status representation.
                self.assertNotIn(setting_value, receipt_text)
                self.assertNotIn(setting_value, stdout_text)

    def test_receipt_path_outside_ignored_directories_is_rejected(self):
        environment = valid_environment()
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "must-not-be-written.json"
            stderr = io.StringIO()
            with patch.dict(os.environ, environment, clear=True), contextlib.redirect_stderr(stderr):
                status = main(["--output", str(receipt)])

            self.assertEqual(status, 2)
            self.assertFalse(receipt.exists())
            self.assertNotIn("a" * 64, stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
