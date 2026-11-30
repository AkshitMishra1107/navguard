"""Generate a private stack template for synthetic Athena parity checks."""

import argparse
from pathlib import Path

from navguard.config import ROOT
from navguard.deployment import prepare_athena_validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".work/athena-validation/template.json")
    output = parser.parse_args().output
    prepare_athena_validation(ROOT, output)
    print(output)


if __name__ == "__main__":
    main()
