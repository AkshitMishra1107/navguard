"""Install project verification wheels with an explicit network allowlist.

Run with Python -I -S to avoid user/site startup hooks. This adds restrictions;
it does not change proxies, TLS validation, firewall rules or approval settings.
Dependencies are installed privately under .work/dependencies, not system-wide.
"""

from __future__ import annotations

import http.client
import ipaddress
import socket
import sys
import sysconfig
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import getproxies

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"pypi.org", "files.pythonhosted.org"}
REQUIREMENTS = [
    "duckdb>=1.3,<2", "PyYAML>=6,<7", "markdown-it-py>=3,<5", "dbt-duckdb>=1.9,<2",
    "ruff>=0.11,<1", "yamllint>=1.35,<2", "sqlfluff>=3.4,<5",
    "sqlfluff-templater-dbt>=3.4,<5",
    "boto3>=1.38,<2", "dbt-athena>=1.9,<2", "cfn-lint>=1,<2",
]


def restrict_network(*, proxies=None, allowed_hosts=None):
    hosts = frozenset(HOSTS if allowed_hosts is None else allowed_hosts)
    if not hosts:
        raise ValueError("An explicit HTTPS destination allowlist is required")
    allowed_addresses = set()
    resolve = socket.getaddrinfo

    def hostname(value):
        text = value.decode("ascii") if isinstance(value, bytes) else str(value)
        return text.rstrip(".").lower()

    proxy_ports = {}
    for scheme, value in (getproxies() if proxies is None else proxies).items():
        if scheme not in {"http", "https"}:
            continue
        parsed = urlsplit(value if "://" in value else "http://" + value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise PermissionError("Dependency setup requires a configured HTTP(S) proxy")
        proxy_ports.setdefault(hostname(parsed.hostname), set()).add(parsed.port or (443 if parsed.scheme == "https" else 80))

    original_tunnel = http.client.HTTPConnection.set_tunnel

    def guarded_tunnel(connection, host, port=None, headers=None):
        if hostname(host) not in hosts or (port or 443) != 443:
            raise PermissionError("Dependency setup blocked a non-PyPI proxy tunnel")
        return original_tunnel(connection, host, port or 443, headers)

    def guarded_resolve(host, port, *args, **kwargs):
        name = hostname(host)
        if name not in hosts and name not in proxy_ports:
            raise PermissionError("Dependency setup blocked a non-PyPI destination")
        if (name in hosts and str(port) != "443") or (name not in hosts and int(port) not in proxy_ports[name]):
            raise PermissionError("Dependency setup blocked an unapproved transport port")
        results = resolve(host, port, *args, **kwargs)
        for result in results:
            allowed_addresses.add((str(ipaddress.ip_address(result[4][0])), int(port)))
        return results

    def audit(event, args):
        if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
            if hostname(args[0]) not in hosts | proxy_ports.keys():
                raise PermissionError("Dependency setup blocked a non-PyPI lookup")
        elif event == "socket.connect":
            address = args[1]
            if not isinstance(address, tuple) or len(address) < 2:
                raise PermissionError("Dependency setup blocked an unapproved connection")
            if (str(ipaddress.ip_address(address[0])), address[1]) not in allowed_addresses:
                raise PermissionError("Dependency setup blocked an unapproved network address")
        elif event == "http.client.send":
            connection = args[0]
            target = getattr(connection, "_tunnel_host", None) or connection.host
            port = getattr(connection, "_tunnel_port", None) or connection.port
            if hostname(target) not in hosts or port != 443:
                raise PermissionError("Dependency setup blocked a non-PyPI HTTP request")
        elif event in {"socket.sendto", "socket.sendmsg", "subprocess.Popen", "os.system", "os.posix_spawn"}:
            raise PermissionError("Dependency setup blocked an unmonitored network or child process")

    socket.getaddrinfo = guarded_resolve
    http.client.HTTPConnection.set_tunnel = guarded_tunnel
    sys.addaudithook(audit)


def main():
    if not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("Run this installer with python -I -S")
    # Load only the runtime's existing pip; do not execute site .pth hooks.
    sys.path.append(sysconfig.get_path("purelib"))
    restrict_network()
    from pip._internal.cli.main import main as pip_main

    target = ROOT / ".work/dependencies"
    target.mkdir(parents=True, exist_ok=True)
    result = pip_main([
        "--isolated", "--disable-pip-version-check", "--no-input", "--keyring-provider", "disabled",
        "install", "--index-url", "https://pypi.org/simple", "--only-binary", ":all:",
        "--retries", "0", "--timeout", "12", "--no-cache-dir", "--no-compile",
        "--target", str(target), *REQUIREMENTS,
    ])
    raise SystemExit(result)


if __name__ == "__main__":
    main()
