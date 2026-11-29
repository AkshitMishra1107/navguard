import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


class CloudStateTests(unittest.TestCase):
    def test_access_errors_do_not_become_missing_state(self):
        from navguard.cloud import download_state

        with tempfile.TemporaryDirectory() as folder:
            client = Mock()
            client.list_objects_v2.side_effect = PermissionError('denied')
            with self.assertRaises(PermissionError):
                download_state(client, 'private-bucket', Path(folder) / 'state.duckdb')
            client.download_file.assert_not_called()

    def test_missing_key_and_successful_atomic_download(self):
        from navguard.cloud import download_state

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'state.duckdb'
            client = Mock()
            client.list_objects_v2.return_value = {'Contents': []}
            self.assertFalse(download_state(client, 'private-bucket', target))
            client.list_objects_v2.return_value = {'Contents': [{'Key': 'state/navguard.duckdb'}]}
            client.download_file.side_effect = lambda _bucket, _key, path: Path(path).write_bytes(b'verified-state')
            self.assertTrue(download_state(client, 'private-bucket', target))
            self.assertEqual(target.read_bytes(), b'verified-state')

    def test_failed_transfer_never_installs_partial_state(self):
        from navguard.cloud import download_state

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'state.duckdb'
            client = Mock()
            client.list_objects_v2.return_value = {'Contents': [{'Key': 'state/navguard.duckdb'}]}

            def broken(_bucket, _key, path):
                Path(path).write_bytes(b'partial')
                raise OSError('network interrupted')

            client.download_file.side_effect = broken
            with self.assertRaises(OSError):
                download_state(client, 'private-bucket', target)
            self.assertFalse(target.exists())
