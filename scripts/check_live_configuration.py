"""Check whether explicit live-data activation settings are ready."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from navguard.operations import evaluate_live_configuration

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def _private_receipt_path(value: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = REPOSITORY_ROOT / candidate
    resolved = candidate.resolve(strict=False)
    allowed_roots = (
        (REPOSITORY_ROOT / ".work").resolve(strict=False),
        (REPOSITORY_ROOT / "data").resolve(strict=False),
    )
    if resolved.suffix.lower() != ".json" or not any(
        resolved != root and resolved.is_relative_to(root) for root in allowed_roots
    ):
        raise ValueError
    return resolved


def _write_receipt(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Re-resolve after creating parent directories, so a symlinked path cannot
    # redirect the receipt outside the ignored private output roots.
    checked = _private_receipt_path(str(path))
    if checked != path:
        raise ValueError
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=".live-preflight-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary_name, path)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        metavar="PRIVATE_JSON",
        help="write a boolean-only receipt below the ignored .work/ or data/ directory",
    )
    args = parser.parse_args(argv)

    output: Path | None = None
    if args.output:
        try:
            output = _private_receipt_path(args.output)
        except (OSError, RuntimeError, ValueError):
            print(
                "Receipt output must be a JSON file below the ignored .work/ or data/ directory.",
                file=sys.stderr,
            )
            return 2

    payload = evaluate_live_configuration()
    if output is not None:
        try:
            _write_receipt(output, payload)
        except (OSError, RuntimeError, ValueError):
            print("Could not write the private preflight receipt.", file=sys.stderr)
            return 2

    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
