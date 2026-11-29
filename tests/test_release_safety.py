import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, 'path', [str(ROOT / 'scripts'), *sys.path]):
        spec.loader.exec_module(module)
    return module


class ReleaseSafetyTests(unittest.TestCase):
    def test_private_tracked_files_are_rejected_before_export_filtering(self):
        module = script('check_repository')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('.env', 'data/private.sqlite', 'extra/credential.key'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('dummy test value', encoding='utf-8')
                self.assertTrue(module.inspect_public_file(path, root), name)
            example = root / '.env.example'
            example.write_text('GEMINI_API_KEY=\n', encoding='utf-8')
            self.assertFalse(module.inspect_public_file(example, root))

    def test_cleanup_preserves_data_and_rejects_arbitrary_targets(self):
        module = script('cleanup')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cache = root / '.pytest_cache'
            cache.mkdir()
            data = root / 'data'
            data.mkdir()
            (data / 'important.txt').write_text('keep', encoding='utf-8')
            with self.assertRaises(ValueError):
                module.remove(root, [data])
            (root / 'alias').mkdir()
            module.remove(root, [root / 'alias/../.pytest_cache'])
            self.assertFalse(cache.exists())
            self.assertTrue((data / 'important.txt').is_file())
