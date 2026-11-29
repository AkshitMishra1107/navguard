"""Install project verification wheels with an explicit network allowlist.

Run with Python -I -S to avoid user/site startup hooks. This adds restrictions;
it does not change proxies, TLS validation, firewall rules or approval settings.
Dependencies are installed privately under .work/dependencies, not system-wide.
"""

from __future__ import annotations

import ipaddress
import socket
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"pypi.org", "files.pythonhosted.org"}
REQUIREMENTS = [
    "duckdb>=1.3,<2", "PyYAML>=6,<7", "markdown-it-py>=3,<5", "dbt-duckdb>=1.9,<2",
    "ruff>=0.11,<1", "yamllint>=1.35,<2", "sqlfluff>=3.4,<5",
    "sqlfluff-templater-dbt>=3.4,<5",
]


def restrict_network():
    allowed_addresses = set()
    resolve = socket.getaddrinfo

    def hostname(value):
        return value.decode("ascii") if isinstance(value, bytes) else str(value)

    def guarded_resolve(host, port, *args, **kwargs):
        if hostname(host).rstrip(".").lower() not in HOSTS:
            raise PermissionError("Dependency setup blocked a non-PyPI destination")
        if str(port) != "443":
            raise PermissionError("Dependency setup allows HTTPS only")
        results = resolve(host, port, *args, **kwargs)
        for result in results:
            allowed_addresses.add(str(ipaddress.ip_address(result[4][0])))
        return results

    def audit(event, args):
        if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
            if hostname(args[0]).rstrip(".").lower() not in HOSTS:
                raise PermissionError("Dependency setup blocked a non-PyPI lookup")
        elif event == "socket.connect":
            address = args[1]
            if not isinstance(address, tuple) or len(address) < 2 or address[1] != 443:
                raise PermissionError("Dependency setup blocked a non-HTTPS connection")
            if str(ipaddress.ip_address(address[0])) not in allowed_addresses:
                raise PermissionError("Dependency setup blocked an unapproved network address")
        elif event in {"socket.sendto", "socket.sendmsg", "subprocess.Popen", "os.system", "os.posix_spawn"}:
            raise PermissionError("Dependency setup blocked an unmonitored network or child process")

    socket.getaddrinfo = guarded_resolve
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
