import json
import unittest

from navguard.config import NOTICE, ROOT


class PowerBIStructureTests(unittest.TestCase):
    def test_report_metadata_declares_pbir_format_with_pages(self):
        report = ROOT / "dashboard/NAVGuard.Report"
        project_format = json.loads((report / "definition.pbir").read_text(encoding="utf-8"))
        definition_format = json.loads((report / "definition/version.json").read_text(encoding="utf-8"))
        self.assertEqual(project_format["version"], "4.0")
        self.assertEqual(definition_format["version"], "2.0.0")

    def test_report_pages_bind_to_real_model_fields(self):
        folder = ROOT / "dashboard"
        model_path = folder / "NAVGuard.SemanticModel/model.bim"
        if not model_path.exists():
            self.skipTest("Generate the Power BI source project before checking its bindings")
        model = json.loads(model_path.read_text(encoding="utf-8"))["model"]
        for table in model["tables"]:
            names = [item["name"].casefold() for item in table["columns"] + table.get("measures", [])]
            self.assertEqual(len(names), len(set(names)), f"Case-insensitive model name collision in {table['name']}")
        entities = {
            table["name"]: {column["name"] for column in table["columns"]}
            | {measure["name"] for measure in table.get("measures", [])}
            for table in model["tables"]
        }
        pages = folder / "NAVGuard.Report/definition/pages"
        metadata = json.loads((pages / "pages.json").read_text(encoding="utf-8"))
        self.assertEqual(len(metadata["pageOrder"]), 5)
        for name in metadata["pageOrder"]:
            page = json.loads((pages / name / "page.json").read_text(encoding="utf-8"))
            footer = (pages / name / "visuals/disclaimer/visual.json").read_text(encoding="utf-8")
            self.assertIn(NOTICE, footer)
            for path in (pages / name / "visuals").glob("*/visual.json"):
                visual = json.loads(path.read_text(encoding="utf-8"))
                position = visual["position"]
                self.assertLessEqual(position["x"] + position["width"], page["width"])
                self.assertLessEqual(position["y"] + position["height"], page["height"])
                for role in visual["visual"].get("query", {}).get("queryState", {}).values():
                    for projection in role["projections"]:
                        field = next(iter(projection["field"].values()))
                        table = field["Expression"]["SourceRef"]["Entity"]
                        self.assertIn(field["Property"], entities[table])
