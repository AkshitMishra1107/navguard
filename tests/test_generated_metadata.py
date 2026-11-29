"""Generated artifacts must remain reproducible on Windows and Linux."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from navguard.config import ROOT


class GeneratedMetadataTests(unittest.TestCase):
    def test_generators_emit_lf_and_are_byte_stable_from_crlf_template(self):
        modules = []
        for name in ("generate_metadata", "generate_infra"):
            spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules.append(module)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for directory in ("dbt/models", "docs", "infra"):
                (root / directory).mkdir(parents=True)
            template = (ROOT / "infra/template.yaml").read_text(encoding="utf-8")
            (root / "infra/template.yaml").write_bytes(template.replace("\n", "\r\n").encode())
            paths = [root / name for name in (
                "dbt/models/schema.yml", "dbt/models/sources.yml", "docs/source-to-target.md", "infra/template.yaml"
            )]
            for module in modules:
                with patch.object(module, "ROOT", root):
                    module.generate()
            original = {path: path.read_bytes() for path in paths}
            for path, body in original.items():
                self.assertNotIn(b"\r\n", body, path.name)
                self.assertTrue(body.endswith(b"\n"), path.name)
            for module in modules:
                with patch.object(module, "ROOT", root):
                    module.generate()
            self.assertEqual({path: path.read_bytes() for path in paths}, original)


if __name__ == "__main__":
    unittest.main()
