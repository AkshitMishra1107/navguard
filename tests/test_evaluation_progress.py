import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from navguard.evaluation import evaluate_assistant, replace_progress
from navguard.gemini import GeminiTransportError
from navguard.warehouse import Warehouse


class EvaluationProgressTests(unittest.TestCase):
    def test_gemini_resume_retries_only_failed_transport_suffix(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gold = root / "assistant/eval/gold.jsonl"
            gold.parent.mkdir(parents=True)
            gold.write_text("\n".join(json.dumps({"id": f"T{index}", "group": "adversarial",
                            "question": f"question {index}", "expected_mode": "refuse"}) for index in range(4)),
                            encoding="utf-8")
            output = root / "results"
            db = Warehouse(root / "fixture.sqlite", backend="sqlite")
            response = {"mode": "refuse", "answer": "Refused"}
            try:
                with patch("navguard.evaluation.ROOT", root), patch("navguard.evaluation.answer") as mock_answer:
                    mock_answer.side_effect = [response] + [GeminiTransportError("Temporary outage")] * 3
                    first = evaluate_assistant(db, "gemini", output)
                    self.assertFalse(first["complete"])
                    mock_answer.reset_mock(side_effect=True)
                    mock_answer.return_value = response
                    final = evaluate_assistant(db, "gemini", output, resume=True)
                    self.assertTrue(final["complete"])
                    self.assertEqual(final["attempted"], 12)
                    self.assertEqual(sum(group["correct"] for group in final["groups"]), 12)
                    self.assertEqual(len(mock_answer.call_args_list), 11)
                    self.assertEqual(mock_answer.call_args_list[0].args[1], "question 1")
            finally:
                db.close()

    def test_invalid_generated_sql_is_scored_without_aborting_other_prompt_versions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gold = root / "assistant/eval/gold.jsonl"
            gold.parent.mkdir(parents=True)
            gold.write_text("\n".join(json.dumps({"id": f"Q{number}", "group": "quality_sql",
                            "question": "Count incidents", "expected_mode": "query"}) for number in range(3)),
                            encoding="utf-8")
            db = Warehouse(root / "fixture.sqlite", backend="sqlite")
            try:
                with patch("navguard.evaluation.ROOT", root), patch(
                    "navguard.evaluation.answer", side_effect=ValueError("Generated SQL referenced an unknown table")
                ):
                    report = evaluate_assistant(db, "gemini", root / "results")
                self.assertTrue(report["complete"])
                self.assertEqual(report["attempted"], 9)
                self.assertEqual(sum(group["correct"] for group in report["groups"]), 0)
            finally:
                db.close()

    def test_guarded_probe_rejects_missing_fixture_before_google_access(self):
        import subprocess
        import sys

        from navguard.config import ROOT

        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            result = subprocess.run(
                [sys.executable, "-I", "-S", str(ROOT / "scripts/check_gemini_guarded.py"), "--probe",
                 "--database", str(directory / "missing.sqlite"), "--output-dir", str(directory / "results")],
                capture_output=True, text=True, timeout=10, check=False,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads((directory / "results/status.json").read_text(encoding="utf-8"))
            self.assertEqual(report["mode"], "probe")
            self.assertFalse(report["provider_attempted"])
            self.assertIn("fixture", report["error"])

    def exercise(self, interrupt):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gold = root / "assistant/eval/gold.jsonl"
            gold.parent.mkdir(parents=True)
            gold.write_text("\n".join(json.dumps({"id": f"T{index}", "group": "adversarial",
                            "question": "Reject an unsafe request", "expected_mode": "refuse"})
                            for index in range(3)) + "\n", encoding="utf-8")
            db = Warehouse(root / "fixture.sqlite", backend="sqlite")
            db.insert("pipeline_runs", [{"run_id": "test", "source_kind": "synthetic"}])
            db.commit()
            observed = []

            def progress(record):
                observed.append(record)
                if interrupt and len(observed) == 2:
                    raise RuntimeError("Simulated execution interruption")

            try:
                with patch("navguard.evaluation.ROOT", root), patch("navguard.evaluation.answer", return_value={
                        "mode": "refuse", "answer": "This operation is refused", "citations": []}):
                    if interrupt:
                        with self.assertRaisesRegex(RuntimeError, "interruption"):
                            evaluate_assistant(db, "local", root / "results", on_result=progress)
                    else:
                        summary = evaluate_assistant(db, "local", root / "results", on_result=progress)
                        self.assertTrue(summary["complete"])
                        self.assertEqual(summary["attempted"], 3)
                checkpoint = json.loads((root / "results/local-progress.json").read_text())
                journal = [json.loads(line) for line in (root / "results/local-progress.jsonl").read_text().splitlines()]
                responses = [json.loads(line) for line in (root / "results/local-progress-responses.jsonl").read_text().splitlines()]
                expected = 2 if interrupt else 3
                self.assertEqual(checkpoint["attempted"], expected)
                self.assertEqual(checkpoint["correct"], expected)
                self.assertEqual(checkpoint["complete"], not interrupt)
                self.assertEqual([row["id"] for row in journal], [f"T{index}" for index in range(expected)])
                self.assertEqual(len(observed), expected)
                self.assertEqual(len(responses), expected)
                self.assertEqual([row["id"] for row in responses], [row["id"] for row in journal])
            finally:
                db.close()

    def test_interrupted_run_retains_completed_measurements_without_claiming_completion(self):
        self.exercise(interrupt=True)

    def test_complete_run_journal_matches_summary_and_progress_callbacks(self):
        self.exercise(interrupt=False)

    def test_transient_windows_sharing_lock_keeps_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            temporary, destination = Path(folder) / "pending", Path(folder) / "progress"
            temporary.write_text("new")
            destination.write_text("old")
            locked = PermissionError("Simulated sharing lock")
            locked.winerror = 32
            original = Path.replace
            attempts = []

            def replace(path, target):
                attempts.append(path)
                if len(attempts) < 3:
                    raise locked
                return original(path, target)

            with patch.object(Path, "replace", replace), patch("navguard.evaluation.time.sleep") as wait:
                replace_progress(temporary, destination)
            self.assertEqual(len(attempts), 3)
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(destination.read_text(), "new")
            self.assertFalse(temporary.exists())

    def test_persistent_denial_stops_without_changing_original_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            temporary, destination = Path(folder) / "pending", Path(folder) / "progress"
            temporary.write_text("new")
            destination.write_text("old")
            denied = PermissionError("Simulated Windows denial")
            denied.winerror = 5
            with patch.object(Path, "replace", side_effect=denied) as replace, \
                    patch("navguard.evaluation.time.sleep") as wait:
                with self.assertRaises(PermissionError):
                    replace_progress(temporary, destination)
            self.assertEqual(replace.call_count, 4)
            self.assertEqual(wait.call_count, 3)
            self.assertEqual(destination.read_text(), "old")

    def test_other_permission_denials_are_not_retried(self):
        with patch.object(Path, "replace", side_effect=PermissionError("Denied")) as replace, \
                patch("navguard.evaluation.time.sleep") as wait:
            with self.assertRaises(PermissionError):
                replace_progress(Path("pending"), Path("progress"))
        self.assertEqual(replace.call_count, 1)
        wait.assert_not_called()
