"""Prove installer isolation before any external dependency request."""

import json
import subprocess
import sys
import unittest

from navguard.config import ROOT


class InstallerIsolationTests(unittest.TestCase):
    def test_service_check_allowlist_does_not_retain_pypi_destinations(self):
        code = """
import http.client, json, runpy, socket
guard = runpy.run_path('scripts/install_runtime_guarded.py')
guard['restrict_network'](proxies={}, allowed_hosts={'generativelanguage.googleapis.com'})
connection = http.client.HTTPConnection('generativelanguage.googleapis.com', 443)
connection.set_tunnel('generativelanguage.googleapis.com', 443)
blocked = []
for host in ('pypi.org', 'files.pythonhosted.org', 'dc.services.visualstudio.com'):
    try:
        socket.getaddrinfo(host, 443)
    except PermissionError:
        blocked.append(host)
print(json.dumps(blocked))
"""
        result = subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=15, check=True)
        self.assertEqual(json.loads(result.stdout), ["pypi.org", "files.pythonhosted.org", "dc.services.visualstudio.com"])
    def test_unrelated_dns_and_unapproved_connections_are_denied(self):
        code = """
import json, runpy, socket
guard = runpy.run_path('scripts/install_runtime_guarded.py')
guard['restrict_network'](proxies={})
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

    def test_configured_proxy_allows_only_https_tunnels_to_pypi(self):
        code = """
import http.client, json, runpy, socket, sys
socket.getaddrinfo = lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('192.0.2.1', 8080))]
guard = runpy.run_path('scripts/install_runtime_guarded.py')
guard['restrict_network'](proxies={'https': 'http://proxy.invalid:8080'})
socket.getaddrinfo('proxy.invalid', 8080)
with socket.socket() as connection:
    sys.audit('socket.connect', connection, ('192.0.2.1', 8080))
approved = http.client.HTTPConnection('proxy.invalid', 8080)
approved.set_tunnel('pypi.org', 443)
sys.audit('http.client.send', approved, b'CONNECT pypi.org:443 HTTP/1.1')
blocked = []
try:
    approved.set_tunnel('dc.services.visualstudio.com', 443)
except PermissionError:
    blocked.append('unrelated_tunnel')
try:
    direct = http.client.HTTPConnection('proxy.invalid', 8080)
    sys.audit('http.client.send', direct, b'POST / HTTP/1.1')
except PermissionError:
    blocked.append('untunneled_proxy_request')
print(json.dumps(blocked))
"""
        result = subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=15, check=True)
        self.assertEqual(json.loads(result.stdout), ["unrelated_tunnel", "untunneled_proxy_request"])
