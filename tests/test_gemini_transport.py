import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from navguard.credentials import load_windows_gemini, save_windows_gemini
from navguard.gemini import NoRedirect, request_json, resolve_model


class GeminiTransportTests(unittest.TestCase):
    def test_network_failures_report_sanitized_cause(self):
        opener = MagicMock()
        opener.open.side_effect = URLError(TimeoutError("private connection detail"))
        with patch("navguard.gemini.build_opener", return_value=opener), patch("navguard.gemini.time.sleep"):
            with self.assertRaisesRegex(ValueError, "TimeoutError") as raised:
                request_json("/models", "test-credential")
        self.assertNotIn("private connection detail", str(raised.exception))

    def test_transient_errors_retry_without_discarding_key(self):
        response = io.BytesIO(b'{"ok":true}')
        opener = MagicMock()
        opener.open.side_effect = [HTTPError("https://example.invalid", 503, "busy", {}, None), response]
        with patch("navguard.gemini.build_opener", return_value=opener), patch("navguard.gemini.time.sleep") as pause:
            self.assertEqual(request_json("/models", "test-credential"), {"ok": True})
            self.assertEqual(opener.open.call_count, 2)
            pause.assert_called_once()
        request = opener.open.call_args.args[0]
        self.assertNotIn("test-credential", request.full_url)

    def test_auth_errors_do_not_retry_or_disclose_response(self):
        opener = MagicMock()
        opener.open.side_effect = HTTPError("https://example.invalid", 403, "private server text", {}, None)
        with patch("navguard.gemini.build_opener", return_value=opener), patch("navguard.gemini.time.sleep") as pause:
            with self.assertRaisesRegex(ValueError, r"HTTP 403 after 1 attempt"):
                request_json("/models", "test-credential")
            self.assertEqual(opener.open.call_count, 1)
            pause.assert_not_called()

    def test_retry_budget_and_redirect_rejection(self):
        opener = MagicMock()
        opener.open.side_effect = HTTPError("https://example.invalid", 503, "busy", {"Retry-After": "999"}, None)
        with patch("navguard.gemini.build_opener", return_value=opener), patch("navguard.gemini.time.sleep") as pause:
            with self.assertRaisesRegex(ValueError, "after 3 attempts"):
                request_json("/models", "test-credential")
            self.assertEqual(opener.open.call_count, 3)
            self.assertTrue(all(call.args[0] <= 20 for call in pause.call_args_list))
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid"))

    def test_model_discovery_pages_and_caches_only_nonsecret_metadata(self):
        pages = [
            {"models": [{"name": "models/gemini-3.9-flash", "supportedGenerationMethods": ["generateContent"]}],
             "nextPageToken": "page/2"},
            {"models": [{"name": "models/gemini-3.10-flash", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/gemini-9.0-flash-preview", "supportedGenerationMethods": ["generateContent"]}]},
        ]
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            with patch("navguard.gemini.request_json", side_effect=pages) as fetch:
                self.assertEqual(resolve_model("test-credential", Path(directory)), "gemini-3.10-flash")
            self.assertIn("pageToken=page%2F2", fetch.call_args.args[0])
            settings = Path(directory) / "data/private/gemini-settings.json"
            self.assertNotIn("test-credential", settings.read_text())
            self.assertEqual(json.loads(settings.read_text())["model"], "gemini-3.10-flash")

    @unittest.skipUnless(os.name == "nt", "Requires Windows DPAPI")
    def test_encrypted_credentials_round_trip_and_respect_environment(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            save_windows_gemini(root, "non-secret-test-credential", "model-example")
            self.assertNotIn(b"non-secret-test-credential", (root / "data/private/gemini-key.dpapi").read_bytes())
            load_windows_gemini(root)
            self.assertEqual(os.environ["GEMINI_API_KEY"], "non-secret-test-credential")
            self.assertEqual(os.environ["GEMINI_MODEL"], "model-example")
            os.environ["GEMINI_API_KEY"] = "explicit-environment-value"
            load_windows_gemini(root)
            self.assertEqual(os.environ["GEMINI_API_KEY"], "explicit-environment-value")
