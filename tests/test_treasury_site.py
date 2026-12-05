import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from navguard.treasury_site import build_operations

ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    spec = spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TreasuryPublicationTests(unittest.TestCase):
    def reports(self):
        rates = [{"record_date": "2026-12-04", "annualized_effective_rate_percent": "3.33",
                  "daily_factor": "0.000089751"}]
        report = {"schema_version": 1, "rates": rates,
                  "window": {"start_date": "2026-09-06", "end_date": "2026-12-04"},
                  "summary": {"record_count": 1, "latest_record_date": "2026-12-04", "latest_rate_percent": "3.33",
                              "latest_daily_factor": "0.000089751", "new_record_count": 0,
                              "corrected_record_count": 0, "removed_record_count": 0}}
        receipt = {"status": "success", "stale": False, "fetched_at": "2026-12-04T22:00:00+00:00",
                   "source_age_days": 0, "pages": 1, "row_count": 1, "latest_record_date": "2026-12-04",
                   "window": report["window"],
                   "raw_pages": [{"path": "C:/private/local/capture.json", "sha256": "a" * 64, "bytes": 500}]}
        return report, receipt

    def test_publishes_exact_rates_and_receipt_without_local_paths(self):
        report, receipt = self.reports()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text('<nav></nav>', encoding="utf-8")
            page = build_operations(report, receipt, root / "operations",
                                    run_url="https://github.com/AkshitMishra1107/navguard/actions/runs/123")
            text = page.read_text(encoding="utf-8")
            self.assertIn("3.33", text)
            self.assertIn('scope="row">2026-12-04', text)
            self.assertIn('aria-labelledby="chart-title chart-description"', text)
            public_receipt = (page.parent / "receipt.json").read_text(encoding="utf-8")
            self.assertNotIn("private/local", public_receipt)
            self.assertNotIn('"path"', public_receipt)
            self.assertIn('operations/index.html', (root / "index.html").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((page.parent / "data.json").read_text())["rates"], report["rates"])

    def test_refuses_stale_failed_mismatched_and_untrusted_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            for key, value in (("stale", True), ("status", "failed"), ("row_count", 2),
                               ("latest_record_date", "2026-12-03")):
                report, receipt = self.reports()
                receipt[key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    build_operations(report, receipt, Path(directory))
            report, receipt = self.reports()
            with self.assertRaises(ValueError):
                build_operations(report, receipt, Path(directory), run_url="https://elsewhere.invalid/")

    def test_exact_duplicate_raw_rows_reconcile_with_unique_published_rows(self):
        report, receipt = self.reports()
        report["summary"]["duplicate_count"] = 2
        receipt["row_count"] = 3
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(build_operations(report, receipt, Path(directory)).is_file())

    def test_watchdog_checks_elapsed_capture_and_source_age(self):
        monitor = load_script("treasury_alert")
        _, receipt = self.reports()
        for now, passes in ((datetime(2026, 12, 5, 8, tzinfo=timezone.utc), True),
                            (datetime(2026, 12, 7, 8, tzinfo=timezone.utc), False)):
            def opener(_request, timeout):
                self.assertEqual(timeout, 30)
                return io.BytesIO(json.dumps(receipt).encode())
            with self.subTest(now=now):
                if passes:
                    monitor.check_freshness(now=now, opener=opener)
                else:
                    with self.assertRaises(ValueError):
                        monitor.check_freshness(now=now, opener=opener)

    def test_ci_gate_requires_success_for_the_exact_main_commit(self):
        gate = load_script("check_ci_commit")
        sha = "b" * 40
        run = {"head_sha": sha, "head_branch": "main", "event": "push", "run_number": 1,
               "status": "completed", "conclusion": "success"}
        def response(_request, timeout):
            return io.BytesIO(json.dumps({"workflow_runs": [run]}).encode())
        gate.require_verified_commit(sha, "test-only", opener=response)
        run["conclusion"] = "failure"
        with self.assertRaises(ValueError):
            gate.require_verified_commit(sha, "test-only", opener=response)
        run.update(conclusion="success", head_sha="c" * 40)
        with self.assertRaises(ValueError):
            gate.require_verified_commit(sha, "test-only", opener=response)

    def test_alert_updates_one_issue_and_closes_after_recovery(self):
        monitor = load_script("treasury_alert")
        with patch.object(monitor, "api", side_effect=[[], {"number": 8}]) as api:
            monitor.notify(True, "123")
            self.assertEqual(api.call_args.args[:2], ("POST", "/issues"))
        issue = {"title": monitor.TITLE, "number": 8}
        with patch.object(monitor, "api", side_effect=[[issue], {}]) as api:
            monitor.notify(False, "123")
            self.assertEqual(api.call_args.args[:2], ("PATCH", "/issues/8"))
            self.assertEqual(api.call_args.args[2]["state"], "closed")
