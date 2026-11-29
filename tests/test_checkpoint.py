import importlib.util
import unittest
from pathlib import Path


class CheckpointTests(unittest.TestCase):
    def test_source_credentials_module_is_retained_and_private_data_is_excluded(self):
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("checkpoint_script", root / "scripts/checkpoint.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        files = [p.relative_to(root).as_posix() for p in module.files()]
        self.assertIn("src/navguard/credentials.py", files)
        self.assertIn("scripts/store_gemini_key.py", files)
        for name in module.DELIVERABLES:
            if (root / name).exists():
                self.assertIn(name, files)
        self.assertFalse(any(p.startswith(("data/", ".work/", ".venv/")) for p in files))
        self.assertFalse(any(p.endswith((".dpapi", ".env.local")) for p in files))
        self.assertFalse(any(
            any(part.endswith((".egg-info", ".dist-info")) for part in Path(p).parts)
            for p in files
        ))
