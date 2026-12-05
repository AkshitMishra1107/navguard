import json
import tempfile
import unittest
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CloudFinalizationTests(unittest.TestCase):
    def test_receipt_is_not_created_before_fresh_processing_and_parity(self):
        spec = spec_from_file_location('finalize_cloud_run', ROOT / 'scripts/finalize_cloud_run.py')
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'processing-summary.json').write_text(json.dumps({'healthy': False}), encoding='utf-8')
            (root / 'parity.json').write_text(json.dumps({'success': True}), encoding='utf-8')
            with self.assertRaises(ValueError):
                module.finalize(root)
            self.assertFalse((root / 'pipeline-receipt.json').exists())
            (root / 'processing-summary.json').write_text(json.dumps({'healthy': True, 'latest_run_id': 'observed'}), encoding='utf-8')
            (root / 'heartbeat.json').write_text(json.dumps({'fetched_at': datetime.now(timezone.utc).isoformat()}), encoding='utf-8')
            (root / 'navguard.duckdb').write_bytes(b'test-only-warehouse-content')
            receipt = module.finalize(root)
            self.assertTrue(receipt['downstream_checks_verified'])
            self.assertEqual(receipt['latest_run_id'], 'observed')
            self.assertEqual(len(receipt['warehouse_sha256']), 64)
            (root / 'pipeline-receipt.json').unlink()
            (root / 'parity.json').write_text(json.dumps({'success': False}), encoding='utf-8')
            with self.assertRaises(ValueError):
                module.finalize(root)
            self.assertFalse((root / 'pipeline-receipt.json').exists())
