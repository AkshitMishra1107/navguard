import importlib.util
import tempfile
import unittest
from pathlib import Path

from navguard.incidents import update_incidents
from navguard.warehouse import Warehouse


class IncidentTests(unittest.TestCase):
    def test_deduplication_verified_closure_and_exception(self):
        backends = ["sqlite"] + (["duckdb"] if importlib.util.find_spec("duckdb") else [])
        for backend in backends:
            with self.subTest(backend=backend,
                              native_behavior="incident_verified_recovery" if backend == "duckdb" else None):
                self.exercise(backend)

    def exercise(self, backend):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "test.db", backend=backend)
            evidence = dict(
                rule_id="R-VAL-01",
                scope="900001",
                dimension="validity",
                severity="High",
                status="fail",
                value="-1",
                detail="negative NAV",
            )
            for run in ("1", "2"):
                update_incidents(db, [evidence], run, "2026-11-27T18:00:00+00:00")
            self.assertEqual(len(db.rows("select * from dq_incidents")), 1)
            self.assertEqual(db.rows("select occurrences from dq_incidents")[0]["occurrences"], 2)
            evidence["status"] = "pass"
            for run in ("3", "4"):
                update_incidents(db, [evidence], run, "2026-11-28T18:00:00+00:00")
                self.assertEqual(db.rows("select status from dq_incidents")[0]["status"], "verifying")
            update_incidents(db, [evidence], "5", "2026-11-29T18:00:00+00:00")
            self.assertEqual(db.rows("select status from dq_incidents")[0]["status"], "closed")
            evidence["status"] = "fail"
            update_incidents(db, [evidence], "6", "2026-11-30T18:00:00+00:00")
            db.execute("update dq_incidents set accepted=1")
            evidence["status"] = "pass"
            for i in range(3):
                update_incidents(db, [evidence], str(7 + i), "2026-12-01T18:00:00+00:00")
            self.assertNotEqual(db.rows("select status from dq_incidents")[0]["status"], "closed")
            db.close()


if __name__ == "__main__":
    unittest.main()
