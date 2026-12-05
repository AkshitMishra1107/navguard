"""Maintain one public operational issue without sending email or exposing raw logs."""

import argparse
import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

REPO = "AkshitMishra1107/navguard"
TITLE = "Treasury daily pipeline needs attention"


def api(method, path, body=None):
    request = Request("https://api.github.com/repos/" + REPO + path, method=method,
                      data=json.dumps(body).encode() if body is not None else None,
                      headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                               "Accept": "application/vnd.github+json", "User-Agent": "NAVGuard"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def notify(failed, run_id):
    if not run_id.isdigit():
        raise ValueError("Expected GitHub run identifier")
    matches = []
    for page in range(1, 11):
        issues = api("GET", f"/issues?state=open&creator=github-actions%5Bbot%5D&per_page=100&page={page}")
        matches.extend(issue for issue in issues if issue["title"] == TITLE and "pull_request" not in issue)
        if len(issues) < 100:
            break
    else:
        raise ValueError("Issue query exceeded its pagination bound")
    if failed:
        body = ("The Treasury capture, verification, deployment, or freshness monitor needs attention.\n\n"
                f"Inspect the [workflow run](https://github.com/{REPO}/actions/runs/{run_id}). "
                "The previous verified dashboard remains published; its capture timestamp shows its age.\n\n"
                f"Last observed: {datetime.now(timezone.utc).isoformat()}. "
                "No AMFI capture was enabled by this workflow.")
        if matches:
            api("PATCH", f"/issues/{matches[0]['number']}", {"body": body})
        else:
            api("POST", "/issues", {"title": TITLE, "body": body, "assignees": ["AkshitMishra1107"]})
        print("Operational issue opened or updated")
    else:
        for issue in matches:
            api("PATCH", f"/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
        print("No open Treasury alert remains")


def check_freshness(*, now=None, opener=urlopen):
    now = now or datetime.now(timezone.utc)
    request = Request("https://akshitmishra1107.github.io/navguard/operations/receipt.json",
                      headers={"User-Agent": "NAVGuard freshness monitor", "Cache-Control": "no-cache"})
    with opener(request, timeout=30) as response:
        body = response.read(1024 * 1024 + 1)
    if len(body) > 1024 * 1024:
        raise ValueError("Oversized public receipt")
    report = json.loads(body)
    captured = datetime.fromisoformat(report["fetched_at"])
    if captured.tzinfo is None:
        raise ValueError("Capture time needs a timezone")
    age = (now - captured).total_seconds() / 3600
    source_age = (now.date() - datetime.fromisoformat(report["latest_record_date"]).date()).days
    if report.get("status") != "success" or report.get("stale") is not False or not 0 <= age <= 36 or not 0 <= source_age <= 7:
        raise ValueError("Published Treasury capture is overdue or invalid")
    print(f"Published capture is current ({age:.1f} hours old)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failed", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if args.check_only:
        check_freshness()
    else:
        notify(args.failed, os.environ["GITHUB_RUN_ID"])
