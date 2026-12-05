import importlib.util
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import yaml

from navguard.deployment import prepare_athena_validation, prepare_inline_template
from navguard.warehouse import SCHEMA

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
TEST_ONLY_EVIDENCE_SHA256 = "f" * 64  # Syntactic fixture only; never used as permission proof.


def permission_fixture_environment(valid_until=None):
    expiry = valid_until or (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    return {
        "DATA_USE_ACKNOWLEDGED": "true",
        "DATA_USE_EVIDENCE_SHA256": TEST_ONLY_EVIDENCE_SHA256,
        "DATA_USE_VALID_UNTIL": expiry,
    }


class InfrastructureTests(unittest.TestCase):
    def test_athena_validation_template_is_isolated_and_reuses_source_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "validation.json"
            prepare_athena_validation(ROOT, output)
            template = json.loads(output.read_text(encoding="utf-8"))
        resources = template["Resources"]
        self.assertEqual(
            template["Parameters"]["Namespace"]["AllowedPattern"], "^navguard_validation_[a-z0-9]{6,16}$"
        )
        databases = [
            item["Properties"]["DatabaseInput"]["Name"]["Fn::Sub"]
            for item in resources.values()
            if item["Type"] == "AWS::Glue::Database"
        ]
        self.assertEqual(
            set(databases), {"${Namespace}_raw", "${Namespace}_analytics", "${Namespace}_snapshots"}
        )
        tables = [item["Properties"] for item in resources.values() if item["Type"] == "AWS::Glue::Table"]
        self.assertEqual({item["TableInput"]["Name"] for item in tables}, set(SCHEMA))
        for item in tables:
            name = item["TableInput"]["Name"]
            self.assertEqual(item["DatabaseName"], {"Ref": "RawDatabase"})
            self.assertEqual(
                item["TableInput"]["StorageDescriptor"]["Location"],
                {"Fn::Sub": f"s3://${{CuratedBucket}}/input/{name}/"},
            )
        group = resources["AthenaWorkgroup"]["Properties"]
        self.assertEqual(group["Name"], {"Ref": "Namespace"})
        self.assertTrue(group["RecursiveDeleteOption"])
        self.assertTrue(group["WorkGroupConfiguration"]["EnforceWorkGroupConfiguration"])
        self.assertEqual(group["WorkGroupConfiguration"]["BytesScannedCutoffPerQuery"], 100_000_000)
        self.assertTrue(
            all(resources["CuratedBucket"]["Properties"]["PublicAccessBlockConfiguration"].values())
        )
        self.assertFalse(
            any("Scheduler" in item["Type"] or "Lambda" in item["Type"] for item in resources.values())
        )

    def test_inline_deployment_preserves_intrinsics_and_canonical_code(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "template.json"
            metadata = prepare_inline_template(ROOT, output)
            template = json.loads(output.read_text(encoding="utf-8"))
            function = template["Resources"]["CaptureFunction"]["Properties"]
            self.assertEqual(
                function["InlineCode"], (ROOT / "ingestion/lambda_handler.py").read_text(encoding="utf-8")
            )
            self.assertEqual(function["Handler"], "index.handler")
            self.assertNotIn("CodeUri", function)
            self.assertEqual(template["Outputs"]["RawBucket"]["Value"], {"Ref": "RawBucket"})
            parameters = template["Parameters"]
            self.assertEqual(parameters["DataUseEvidenceSha256"]["Default"], "")
            self.assertEqual(parameters["DataUseEvidenceSha256"]["AllowedPattern"], "^$|^[0-9a-f]{64}$")
            self.assertEqual(parameters["DataUseValidUntil"]["Default"], "")
            capture_checks = template["Conditions"]["CaptureEnabled"]["Fn::And"]
            self.assertEqual(len(capture_checks), 4)
            self.assertEqual(capture_checks[0]["Fn::Equals"][1], "true")
            self.assertEqual(capture_checks[1]["Fn::Equals"][1], "true")
            self.assertEqual(capture_checks[2]["Fn::Not"][0]["Fn::Equals"][1], "")
            self.assertEqual(capture_checks[3]["Fn::Not"][0]["Fn::Equals"][1], "")
            variables = function["Environment"]["Variables"]
            self.assertEqual(variables["DATA_USE_EVIDENCE_SHA256"], {"Ref": "DataUseEvidenceSha256"})
            self.assertEqual(variables["DATA_USE_VALID_UNTIL"], {"Ref": "DataUseValidUntil"})
            self.assertEqual(
                template["Resources"]["MainScheduleResource"]["Properties"]["State"]["Fn::If"][2], "DISABLED"
            )
            self.assertLessEqual(metadata["template_bytes"], 51200)

    def test_healthcheck_never_captures_or_contacts_services(self):
        spec = importlib.util.spec_from_file_location("capture_lambda", ROOT / "ingestion/lambda_handler.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with (
            patch.dict(
                os.environ,
                RAW_BUCKET="raw",
                ALERT_TOPIC="topic",
                SOURCE_PARAMETER="source",
                DATA_USE_ACKNOWLEDGED="false",
                clear=True,
            ),
            patch.object(module, "_clients") as clients,
            patch.object(module, "_download") as download,
        ):
            result = module.handler({"job": "healthcheck"}, None)
            self.assertEqual(
                result, {"status": "ready", "configuration_complete": True, "capture_permitted": False}
            )
            clients.assert_not_called()
            download.assert_not_called()

    def test_capture_permission_requires_ack_hash_and_future_timezone_expiry(self):
        spec = importlib.util.spec_from_file_location(
            "capture_lambda_permission", ROOT / "ingestion/lambda_handler.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        with patch.dict(os.environ, permission_fixture_environment(), clear=True):
            self.assertTrue(module.capture_permitted(now=NOW))

        cases = (
            {**permission_fixture_environment(), "DATA_USE_ACKNOWLEDGED": "false"},
            {**permission_fixture_environment(), "DATA_USE_EVIDENCE_SHA256": "F" * 64},
            {**permission_fixture_environment(), "DATA_USE_VALID_UNTIL": "not-a-date"},
            {**permission_fixture_environment(), "DATA_USE_VALID_UNTIL": "2027-01-01T00:00:00"},
            {**permission_fixture_environment("2026-12-04T11:59:59Z")},
        )
        for environment in cases:
            with (
                self.subTest(environment_keys=sorted(environment)),
                patch.dict(os.environ, environment, clear=True),
            ):
                self.assertFalse(module.capture_permitted(now=NOW))

    def test_capture_rejects_expired_or_invalid_permission_before_clients_or_download(self):
        spec = importlib.util.spec_from_file_location(
            "capture_lambda_expiry", ROOT / "ingestion/lambda_handler.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        expired = permission_fixture_environment("2026-12-04T11:59:59Z")
        malformed = permission_fixture_environment("not-a-date")

        for environment in (expired, malformed):
            with (
                self.subTest(expiry=environment["DATA_USE_VALID_UNTIL"]),
                patch.dict(os.environ, environment, clear=True),
                patch.object(module, "_clients") as clients,
                patch.object(module, "_download") as download,
            ):
                with self.assertRaisesRegex(ValueError, "permission"):
                    module.handler({"scheduled": True}, SimpleNamespace(aws_request_id="test-run"))
                clients.assert_not_called()
                download.assert_not_called()

    def test_all_yaml_is_syntactically_valid(self):
        for directory in ("contracts", "rulebook", "dbt", "infra", ".github"):
            for path in (ROOT / directory).rglob("*.y*ml"):
                if "target" in path.parts or "logs" in path.parts:
                    continue
                with self.subTest(path=path.name):
                    yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)

    def test_capture_lambda_preserves_bytes_and_alerts_failure(self):
        spec = importlib.util.spec_from_file_location("capture_lambda", ROOT / "ingestion/lambda_handler.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        s3, sns, ssm = MagicMock(), MagicMock(), MagicMock()
        ssm.get_parameter.return_value = {
            "Parameter": {"Value": "https://portal.amfiindia.com/spages/NAVAll.txt"}
        }
        body = b"header;source\r\nunchanged bytes\r\n"
        with (
            patch.dict(
                os.environ,
                RAW_BUCKET="raw",
                ALERT_TOPIC="topic",
                SOURCE_PARAMETER="source",
                **permission_fixture_environment(),
            ),
            patch.object(module, "_clients", return_value=(s3, sns, ssm)),
            patch.object(module, "_download", return_value=(body, 200)),
        ):
            result = module.handler({"scheduled": True}, SimpleNamespace(aws_request_id="test-run"))
            calls = s3.put_object.call_args_list
            self.assertEqual(calls[0].kwargs["Body"], body)
            metadata = json.load(io.BytesIO(calls[1].kwargs["Body"]))
            self.assertEqual(metadata["trigger_kind"], "scheduled")
            self.assertEqual(result["run_id"], "test-run")
            sns.publish.assert_not_called()
        with (
            patch.dict(
                os.environ,
                RAW_BUCKET="raw",
                ALERT_TOPIC="topic",
                SOURCE_PARAMETER="source",
                **permission_fixture_environment(),
            ),
            patch.object(module, "_clients", return_value=(s3, sns, ssm)),
            patch.object(module, "_download", side_effect=TimeoutError),
        ):
            with self.assertRaises(TimeoutError):
                module.handler({}, SimpleNamespace(aws_request_id="failed"))
            sns.publish.assert_called_once()
