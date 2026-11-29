"""Save reviewable source milestones without requiring writes to .git."""

import argparse
import hashlib
import json
import os
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = {
    "src",
    "tests",
    "contracts",
    "rulebook",
    "docs",
    "dbt",
    "site",
    "scripts",
    "infra",
    "ingestion",
    "quality",
    "analytics",
    "assistant",
    "dashboard",
    "milestones",
    ".github",
    "requirements",
}
EXCLUDED = {"__pycache__", "target", "logs", "public", "node_modules", "results", ".pbi"}
TOP_LEVEL = {
    "README.md",
    "LICENSE",
    "DATA_NOTICE.md",
    "Makefile",
    "pyproject.toml",
    ".env.example",
    ".gitignore",
    ".gitattributes",
    ".yamllint.yml",
    ".sqlfluff",
    ".pre-commit-config.yaml",
    "requirements.txt",
    "CONTRIBUTING.md",
    "SECURITY.md",
}
DELIVERABLES = {
    "output/release/NAVGuard_Git_History.bundle",
    "output/pdf/NAVGuard_Demonstration_Review.pdf",
    "output/video/NAVGuard_CLI_Demo.mp4",
    "output/video/NAVGuard_CLI_Demo.srt",
    "output/video/NAVGuard_CLI_Demo.md",
}


def files():
    for filename in sorted(TOP_LEVEL):
        path = ROOT / filename
        if path.is_file():
            yield path
    for filename in sorted(DELIVERABLES):
        path = ROOT / filename
        if path.is_file():
            yield path
    for directory in sorted(DIRECTORIES):
        for folder, directories, filenames in os.walk(ROOT / directory):
            directories[:] = sorted(
                name for name in directories
                if name not in EXCLUDED and not name.endswith((".egg-info", ".dist-info"))
            )
            for filename in sorted(filenames):
                path = Path(folder) / filename
                if path.relative_to(ROOT).as_posix() == 'docs/RESUME_NAVGUARD.md':
                    continue
                is_credential_source = path.relative_to(ROOT).as_posix() == "src/navguard/credentials.py"
                if filename.startswith(".env") or (filename.lower().startswith("credentials") and not is_credential_source):
                    continue
                if path.suffix in (
                    ".pyc",
                    ".docx",
                    ".pbix",
                    ".parquet",
                    ".duckdb",
                    ".sqlite",
                    ".pem",
                    ".key",
                ):
                    continue
                yield path


def checkpoint(name: str, summary: str):
    if not re.fullmatch(r"M[0-9]+-[a-z0-9-]+", name):
        raise ValueError("Use a milestone name such as M2-core")
    archive = ROOT / ".milestones" / f"{name}.zip"
    manifest = ROOT / "milestones" / f"{name}.json"
    archive.parent.mkdir(exist_ok=True)
    manifest.parent.mkdir(exist_ok=True)
    if archive.exists() or manifest.exists():
        raise ValueError("Milestones are immutable; choose a new milestone number")
    entries = []
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as output:
        for path in files():
            relative = path.relative_to(ROOT).as_posix()
            body = path.read_bytes()
            entries.append({"path": relative, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
            output.writestr(relative, body)
    record = {
        "milestone": name,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "archive": str(archive.relative_to(ROOT)),
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "files": entries,
        "git_note": "Source snapshot; no fabricated Git commit or retrospective date.",
    }
    manifest.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: record[k] for k in ("milestone", "summary", "archive", "archive_sha256")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("summary")
    arguments = parser.parse_args()
    checkpoint(arguments.name, arguments.summary)
