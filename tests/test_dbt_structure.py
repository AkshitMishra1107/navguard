"""Structural SQL/column validation; explicitly not a dbt engine execution."""

import hashlib
import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import yaml

from navguard.config import ROOT
from navguard.warehouse import Warehouse


@unittest.skipUnless(importlib.util.find_spec("jinja2"), "Jinja2 unavailable for structural SQL validation")
class DbtStructureTests(unittest.TestCase):
    def test_models_compile_to_declared_columns_and_have_no_dependency_cycles(self):
        from jinja2 import Environment, StrictUndefined

        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "structure.db", backend="sqlite")
            db.connection.create_function(
                "md5", 1, lambda value: hashlib.md5(str(value).encode(), usedforsecurity=False).hexdigest()
            )
            db.connection.create_function("concat", -1, lambda *parts: "".join(str(p) for p in parts))
            db.connection.create_function("date_diff", 3, lambda *_: 0)
            environment = Environment(undefined=StrictUndefined)
            environment.globals.update(
                target=SimpleNamespace(type="duckdb"),
                source=lambda _, table: table,
                ref=lambda model: model,
                config=lambda **_: "",
            )
            macro = environment.from_string(
                (ROOT / "dbt/macros/fact_key.sql").read_text(encoding="utf-8")
            ).module
            environment.globals["fact_key"] = macro.fact_key
            metadata = yaml.safe_load((ROOT / "dbt/models/schema.yml").read_text(encoding="utf-8"))
            expected = {model["name"]: [c["name"] for c in model["columns"]] for model in metadata["models"]}
            pending = {
                path.stem: path.read_text(encoding="utf-8") for path in (ROOT / "dbt/models").rglob("*.sql")
            }
            completed = set()
            while pending:
                ready = [
                    name
                    for name, sql in pending.items()
                    if set(re.findall(r"ref\(['\"]([^'\"]+)['\"]\)", sql)) <= completed
                ]
                self.assertTrue(ready, f"Unresolved/cyclic model dependencies: {list(pending)}")
                for name in ready:
                    sql = environment.from_string(pending.pop(name)).render()
                    # SQLite has no EXTRACT syntax. This adaptation is only for structural preparation;
                    # LIMIT 0 does not execute metric values or establish DuckDB/Athena parity.
                    formats = {"year": "%Y", "month": "%m", "day": "%d"}
                    sql = re.sub(
                        r"extract\((year|month|day) from ([^)]+)\)",
                        lambda match, formats=formats: f"strftime('{formats[match[1].lower()]}', {match[2]})",
                        sql,
                        flags=re.I,
                    )
                    db.execute(f"create temp view {name} as {sql}")
                    columns = [c[0] for c in db.execute(f"select * from {name} limit 0").description]
                    self.assertEqual(columns, expected[name], name)
                    completed.add(name)
            self.assertEqual(completed, set(expected))
            db.close()
