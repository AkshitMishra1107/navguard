"""Prove installer isolation before any external dependency request."""

import json
import subprocess
import sys
import unittest

from navguard.config import ROOT


class InstallerIsolationTests(unittest.TestCase):
    def test_unrelated_dns_and_unapproved_connections_are_denied(self):
        code = """
import json, runpy, socket
guard = runpy.run_path('scripts/install_runtime_guarded.py')
guard['restrict_network']()
blocked = []
try:
    socket.getaddrinfo('dc.services.visualstudio.com', 443)
except PermissionError:
    blocked.append('unrelated_dns')
with socket.socket() as connection:
    try:
        connection.connect(('127.0.0.1', 8000))
    except PermissionError:
        blocked.append('unapproved_connection')
print(json.dumps(blocked))
"""
        result = subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=15, check=True)
        self.assertEqual(json.loads(result.stdout), ["unrelated_dns", "unapproved_connection"])
