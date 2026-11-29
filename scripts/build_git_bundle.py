"""Export current public source into a verified continuation of the recovery history.

The original checkout and its Git metadata are never modified. This command
uses a separate temporary repository, checks a fresh clone byte for byte, and
only then replaces the portable bundle. It does not configure a remote or push.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from checkpoint import ROOT, files

RECEIPT = ROOT / "docs/git-bundle-verification.json"
BUNDLE = ROOT / "output/release/NAVGuard_Git_History.bundle"
SECRET_PATTERNS = (
    re.compile(rb"(?:AKIA|ASIA)[A-Z0-9]{16}"),
    re.compile(rb"AIza[A-Za-z0-9_-]{30,}"),
    re.compile(rb"AQ\.[A-Za-z0-9_-]{30,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def git(directory: Path, *arguments: str) -> str:
    environment = os.environ.copy()
    environment.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1")
    # Supplying an identity for this export never changes the user's Git config.
    command = ["git", "-c", "core.autocrlf=false", "-c", "user.name=NAVGuard checkpoint",
               "-c", "user.email=navguard@users.noreply.github.com", *arguments]
    result = subprocess.run(command, cwd=directory, env=environment, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=120)
    if result.returncode:
        raise RuntimeError(f"Git export step {arguments[0]} failed: {result.stderr[-1200:]}")
    return result.stdout.strip()


def public_snapshot() -> dict[str, bytes]:
    snapshot = {}
    for path in files():
        if path in {BUNDLE, RECEIPT}:
            continue
        relative = path.relative_to(ROOT).as_posix()
        body = path.read_bytes()
        if any(pattern.search(body) for pattern in SECRET_PATTERNS):
            raise ValueError(f"Possible credential in public source: {relative}; export stopped")
        snapshot[relative] = body
    if not snapshot or "src/navguard/credentials.py" not in snapshot:
        raise ValueError("Public snapshot is incomplete")
    return snapshot


def build(tag: str, message: str) -> dict:
    if not re.fullmatch(r"milestone/M[0-9]+-[a-z0-9-]+", tag):
        raise ValueError("Use a milestone tag such as milestone/M18-release-history")
    if not BUNDLE.is_file():
        raise FileNotFoundError("The verified recovery bundle is required as the history base")
    snapshot = public_snapshot()
    work = ROOT / ".work"
    work.mkdir(exist_ok=True)
    # TemporaryDirectory is constrained to this checked workspace parent.
    with tempfile.TemporaryDirectory(prefix="git-export-", dir=work) as temporary:
        stage = Path(temporary).resolve()
        if not stage.is_relative_to(work.resolve()):
            raise ValueError("Temporary repository escaped the workspace")
        repository, restored = stage / "repository", stage / "restored"
        git(ROOT, "clone", "--no-hardlinks", str(BUNDLE), str(repository))
        parent = git(repository, "rev-parse", "HEAD")
        existing_tags = git(repository, "tag", "--list", tag)
        if existing_tags:
            raise ValueError("Milestone tags are immutable; choose a new milestone")
        tracked = git(repository, "ls-files", "-z").split("\0")
        for relative in tracked:
            if relative and relative not in snapshot:
                target = repository / relative
                if target.is_file():
                    target.unlink()
        for relative, body in snapshot.items():
            target = repository / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        git(repository, "add", "--all")
        staged = set(git(repository, "ls-files", "-z").split("\0")) - {""}
        if staged != set(snapshot):
            missing = sorted(set(snapshot) - staged)
            extra = sorted(staged - set(snapshot))
            raise ValueError(f"Git staged file set differs from snapshot; missing={missing}; extra={extra}")
        git(repository, "commit", "-m", message)
        head = git(repository, "rev-parse", "HEAD")
        git(repository, "tag", "-a", tag, "-m", message)
        pending = stage / "NAVGuard_Git_History.bundle"
        git(repository, "bundle", "create", str(pending), "--all")
        git(repository, "bundle", "verify", str(pending))
        git(ROOT, "clone", "--no-hardlinks", str(pending), str(restored))
        git(restored, "fsck", "--full")
        if git(restored, "rev-parse", "HEAD") != head:
            raise ValueError("Fresh clone has a different HEAD")
        restored_files = set(git(restored, "ls-files", "-z").split("\0")) - {""}
        if restored_files != set(snapshot):
            raise ValueError("Fresh clone has a different file set")
        hashes = {}
        normalized_text = []
        for relative, body in snapshot.items():
            actual = (restored / relative).read_bytes()
            if actual != body:
                preserve_bytes = relative.startswith(("docs/media/", "dashboard/")) or b"\0" in body
                if preserve_bytes or actual != body.replace(b"\r\n", b"\n"):
                    raise ValueError(f"Fresh clone changed public file content: {relative}")
                normalized_text.append(relative)
            hashes[relative] = digest(actual)
        if git(restored, "status", "--porcelain"):
            raise ValueError("Fresh clone is not clean")
        bundle_bytes = pending.read_bytes()
        # Commit/tag dates are real execution dates; old checkpoints stay intact.
        receipt = {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "parent_commit": parent, "head_commit": head, "milestone_tag": tag,
            "bundle_sha256": digest(bundle_bytes), "tracked_files": len(snapshot),
            "fresh_clone": True, "git_fsck": True, "all_file_content_match": True,
            "text_files_normalized_to_lf": normalized_text,
            "generated_evidence_bytes_preserved": True,
            "original_git_metadata_modified": False, "external_remote_configured": False,
            "published": False, "source_hashes": hashes,
            "scope": "Continuation of the M15 recovery history, not the original Windows Git root",
        }
        replacement = BUNDLE.with_suffix(".pending")
        replacement.write_bytes(bundle_bytes)
        replacement.replace(BUNDLE)
        RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--message", required=True)
    arguments = parser.parse_args()
    result = build(arguments.tag, arguments.message)
    print(json.dumps({key: value for key, value in result.items() if key != "source_hashes"}, indent=2))
