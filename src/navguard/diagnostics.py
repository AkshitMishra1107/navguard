"""Dependency inventory without importing project folders as installed adapters."""

from importlib.metadata import PackageNotFoundError, version
from shutil import which


def diagnostics():
    packages = {}
    for name in (
        "duckdb",
        "PyYAML",
        "dbt-core",
        "dbt-duckdb",
        "dbt-athena",
        "boto3",
        "aws-sam-cli",
        "ruff",
        "yamllint",
        "sqlfluff",
    ):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {"packages": packages, "commands": {name: which(name) for name in ("aws", "sam", "git", "node")}}
