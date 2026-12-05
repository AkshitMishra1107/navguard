"""Require successful main-push CI for the exact commit before scheduled publication."""

import json
import os
import re
from urllib.request import Request, urlopen


def require_verified_commit(sha, token, *, opener=urlopen):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Expected an exact Git commit SHA")
    url = ("https://api.github.com/repos/AkshitMishra1107/navguard/actions/workflows/ci.yml/runs"
           f"?head_sha={sha}&event=push&branch=main&per_page=20")
    request = Request(url, headers={"Authorization": "Bearer " + token,
                                   "Accept": "application/vnd.github+json", "User-Agent": "NAVGuard"})
    with opener(request, timeout=30) as response:
        payload = response.read(2 * 1024 * 1024 + 1)
    if len(payload) > 2 * 1024 * 1024:
        raise ValueError("Oversized CI response")
    runs = json.loads(payload)["workflow_runs"]
    matching = [run for run in runs if run.get("head_sha") == sha and run.get("head_branch") == "main"
                and run.get("event") == "push"]
    latest = max(matching, key=lambda run: (run["run_number"], run.get("run_attempt", 1)), default=None)
    if not latest or latest["status"] != "completed" or latest["conclusion"] != "success":
        raise ValueError("The selected main commit has no successful completed Quality gates run")


if __name__ == "__main__":
    require_verified_commit(os.environ["VERIFIED_SHA"], os.environ["GITHUB_TOKEN"])
    print("Exact main commit has successful Quality gates")
