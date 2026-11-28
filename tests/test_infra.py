import importlib.util
import io
import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import yaml

ROOT = Path(__file__).resolve().parents[1]


class InfrastructureTests(unittest.TestCase):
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
                DATA_USE_ACKNOWLEDGED="true",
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
                DATA_USE_ACKNOWLEDGED="true",
            ),
            patch.object(module, "_clients", return_value=(s3, sns, ssm)),
            patch.object(module, "_download", side_effect=TimeoutError),
        ):
            with self.assertRaises(TimeoutError):
                module.handler({}, SimpleNamespace(aws_request_id="failed"))
            sns.publish.assert_called_once()
