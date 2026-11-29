import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from navguard.assistant import load_local_gemini_settings


class LocalCredentialTests(unittest.TestCase):
    def test_only_explicit_gemini_settings_load_without_overriding_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env.local").write_text(
                'GEMINI_API_KEY=local-test-value\nGEMINI_MODEL="model-example"\nUNRELATED_SETTING=must-not-load\n',
                encoding="utf-8",
            )
            with (
                patch("navguard.assistant.ROOT", root),
                patch.dict(os.environ, {"GEMINI_API_KEY": "already-set"}, clear=True),
            ):
                load_local_gemini_settings()
                self.assertEqual(os.environ["GEMINI_API_KEY"], "already-set")
                self.assertEqual(os.environ["GEMINI_MODEL"], "model-example")
                self.assertNotIn("UNRELATED_SETTING", os.environ)
