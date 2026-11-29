import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from navguard.evaluation import evaluate_assistant
from navguard.warehouse import Warehouse


class EvaluationProgressTests(unittest.TestCase):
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
