import tempfile
import unittest
from pathlib import Path

from navguard.incidents import GitHubIssues, steward_action, update_incidents
from navguard.warehouse import Warehouse


class FakeGitHub(GitHubIssues):
    def __init__(self):
        self.issues = []
        self.labels = []

    def request(self, method, path, body=None):
        if method == "GET":
            return list(self.labels) if path.startswith("/labels") else list(self.issues)
        if path == "/labels":
            self.labels.append(dict(body))
            return body
        if path == "/issues":
            issue = {
                **body,
                "number": len(self.issues) + 1,
                "state": "open",
                "html_url": "https://github.com/example/navguard/issues/1",
            }
            issue["labels"] = [{"name": name} for name in body.get("labels", [])]
            self.issues.append(issue)
            return issue
        issue = self.issues[int(path.rsplit("/", 1)[1]) - 1]
        issue.update(body)
        return issue


class IssueSyncTests(unittest.TestCase):
    def test_issue_creation_dedup_closure_and_human_exception(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "incidents.db", backend="sqlite")
            result = dict(
                rule_id="R-VAL-01",
                scope="900001",
                severity="High",
                dimension="validity",
                status="fail",
                detail="Value -123.4567",
                value="-123.4567",
            )
            update_incidents(db, [result], "r1", "2026-11-28T18:00:00+00:00")
            db.insert("pipeline_runs", [{"run_id": "r1", "source_kind": "live"}])
            github = FakeGitHub()
            self.assertEqual(github.sync(db)[0]["action"], "created")
            self.assertNotIn("-123.4567", github.issues[0]["body"])
            self.assertEqual(github.sync(db), [])
            result["status"] = "pass"
            for i in range(3):
                update_incidents(db, [result], f"r{i + 2}", "2026-11-29T18:00:00+00:00")
            github.sync(db)
            self.assertEqual(github.issues[0]["state"], "closed")
            github.issues[0]["labels"].append({"name": "accepted-exception"})
            github.sync(db)
            self.assertEqual(github.issues[0]["state"], "open")
            incident = db.rows("select * from dq_incidents")[0]
            self.assertEqual(incident["accepted"], 1)
            steward_action(db, incident["incident_key"], "revoke", "Exception ended")
            steward_action(db, incident["incident_key"], "triage", "Parser investigation", "parser bug")
            incident = db.rows("select * from dq_incidents")[0]
            self.assertEqual(incident["root_cause"], "parser bug")
            self.assertEqual(incident["accepted"], 0)
            db.close()
