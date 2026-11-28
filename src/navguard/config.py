from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
NOTICE = "For information only; not investment advice. Excludes taxes, exit loads and benchmarks."


def load_yaml(relative: str) -> dict:
    with (ROOT / relative).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def contract() -> dict:
    return load_yaml("contracts/amfi_nav_daily.yml")


def thresholds() -> dict:
    return load_yaml("rulebook/thresholds.yml")


def rules() -> list[dict]:
    return load_yaml("rulebook/rules.yml")["rules"]
