"""Local incident state and an explicit, idempotent GitHub synchronizer."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from navguard.warehouse import Warehouse

ROOT_CAUSES = {"source change", "source error", "parser bug", "rule too strict", "unknown"}


def steward_action(db: Warehouse, key: str, action: str, reason: str, root_cause: str = "unknown") -> dict:
    if not db.rows("select incident_key from dq_incidents where incident_key=?", [key]) or not reason.strip():
        raise ValueError("An existing incident key and a nonempty review reason are required")
    if root_cause not in ROOT_CAUSES:
        raise ValueError("Unregistered root cause")
    if action == "accept":
        db.execute(
            "update dq_incidents set accepted=1,status='accepted',pass_streak=0,resolved_at=null where incident_key=?",
            [key],
        )
    elif action == "revoke":
        db.execute(
            "update dq_incidents set accepted=0,status='open',pass_streak=0,resolved_at=null where incident_key=?",
            [key],
        )
    elif action == "triage":
        db.execute("update dq_incidents set root_cause=? where incident_key=?", [root_cause, key])
    else:
        raise ValueError("Unknown steward action")
    db.insert(
        "incident_events",
        [
            {
                "event_id": uuid.uuid4().hex,
                "incident_key": key,
                "event_type": f"steward_{action}",
                "at": datetime.now(timezone.utc).isoformat(),
                "detail": f"Steward review: {reason}; root cause: {root_cause}",
            }
        ],
    )
    db.commit()
    return db.rows("select * from dq_incidents where incident_key=?", [key])[0]


def incident_key(rule_id: str, scope: str) -> str:
    return hashlib.sha256(f"{rule_id}|{scope}".encode()).hexdigest()[:24]


def update_incidents(db: Warehouse, results: list[dict], run_id: str, at: str):
    current = {r["incident_key"]: r for r in db.rows("select * from dq_incidents")}
    for result in results:
        key = incident_key(result["rule_id"], result["scope"])
        existing = [current[key]] if key in current else []
        if result["status"] == "skipped":
            # Missing evidence interrupts the consecutive-pass requirement.
            if existing:
                db.execute("update dq_incidents set pass_streak=0 where incident_key=?", [key])
            continue
        if result["status"] == "fail":
            evidence = json.dumps(result)
            if existing:
                db.execute(
                    "update dq_incidents set last_seen=?, status=case when accepted=1 then 'accepted' else 'open' end, resolved_at=null, pass_streak=0, occurrences=occurrences+1, evidence=? where incident_key=?",
                    [at, evidence, key],
                )
                event = "recurrence" if existing[0]["status"] == "closed" else "observed"
            else:
                db.insert(
                    "dq_incidents",
                    [
                        {
                            "incident_key": key,
                            "rule_id": result["rule_id"],
                            "scope": result["scope"],
                            "severity": result["severity"],
                            "dimension": result["dimension"],
                            "status": "open",
                            "first_seen": at,
                            "last_seen": at,
                            "pass_streak": 0,
                            "occurrences": 1,
                            "accepted": 0,
                            "root_cause": "unknown",
                            "evidence": evidence,
                        }
                    ],
                )
                event = "opened"
        elif existing and existing[0]["status"] != "closed" and not existing[0]["accepted"]:
            streak = existing[0]["pass_streak"] + 1
            event = "closed" if streak >= 3 else "verification"
            db.execute(
                "update dq_incidents set pass_streak=?, status=?, resolved_at=? where incident_key=?",
                [streak, "closed" if streak >= 3 else "verifying", at if streak >= 3 else None, key],
            )
        else:
            continue
        db.insert(
            "incident_events",
            [
                {
                    "event_id": uuid.uuid4().hex,
                    "incident_key": key,
                    "run_id": run_id,
                    "event_type": event,
                    "at": at,
                    "detail": result["detail"],
                }
            ],
        )


class GitHubIssues:
    def __init__(self, repository: str, token: str):
        import re

        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or not token:
            raise ValueError("Expected owner/repository and a GitHub token")
        self.base = f"https://api.github.com/repos/{repository}"
        self.token = token

    def request(self, method: str, path: str, body=None):
        request = Request(
            self.base + path,
            data=json.dumps(body).encode() if body is not None else None,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "NAVGuard",
            },
        )
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    def sync(self, db: Warehouse) -> list[dict]:
        # A marker survives a process crash between issue creation and local persistence.
        remote = []
        page = 1
        while True:
            batch = self.request("GET", f"/issues?state=all&per_page=100&page={page}")
            remote.extend(i for i in batch if "pull_request" not in i)
            if len(batch) < 100:
                break
            page += 1
        actions = []
        labels = {label["name"] for label in self.request("GET", "/labels?per_page=100")}
        synthetic = not db.rows("select run_id from pipeline_runs where source_kind='live' limit 1")
        for incident in db.rows("select * from dq_incidents where severity <> 'Low'"):
            marker = f"<!-- navguard:{incident['incident_key']} -->"
            issue = next((i for i in remote if marker in (i.get("body") or "")), None)
            if issue and any(label["name"] == "accepted-exception" for label in issue.get("labels", [])):
                db.execute(
                    "update dq_incidents set accepted=1,status='accepted',resolved_at=null,pass_streak=0 where incident_key=?",
                    [incident["incident_key"]],
                )
                incident["status"] = "accepted"
            state = "closed" if incident["status"] == "closed" else "open"
            evidence = (
                incident["evidence"]
                if synthetic
                else json.dumps(
                    {
                        "rule_id": incident["rule_id"],
                        "scope": incident["scope"],
                        "dimension": incident["dimension"],
                        "severity": incident["severity"],
                        "note": "Detailed values remain in the private warehouse; public metadata only.",
                    }
                )
            )
            body = (
                f"{marker}\nDetected by NAVGuard controls. This is an observation about the input, "
                f"not attribution to a fund house.\n\nRule: `{incident['rule_id']}`\n\n"
                f"Scope: `{incident['scope']}`\n\nFirst seen: {incident['first_seen']}\n\n"
                f"Last failure: {incident['last_seen']}\n\nOccurrences: {incident['occurrences']}\n\n"
                f"Root cause: {incident['root_cause']}\n\nState: {incident['status']}\n\n"
                f"Evidence:\n```json\n{evidence}\n```\n"
            )
            title = f"[{incident['severity']}][{incident['rule_id']}] Control failure: {incident['scope']}"
            if issue is None:
                required_labels = [
                    f"severity:{incident['severity'].lower()}",
                    f"rule:{incident['rule_id']}",
                    f"dimension:{incident['dimension']}",
                ]
                for label in required_labels:
                    if label not in labels:
                        self.request("POST", "/labels", {"name": label, "color": "16785c"})
                        labels.add(label)
                issue = self.request(
                    "POST",
                    "/issues",
                    {
                        "title": title,
                        "body": body,
                        "labels": required_labels,
                    },
                )
                remote.append(issue)
                if state == "closed":
                    self.request("PATCH", f"/issues/{issue['number']}", {"state": "closed"})
                actions.append({"action": "created", "number": issue["number"]})
            elif issue["state"] != state or issue.get("body") != body:
                self.request("PATCH", f"/issues/{issue['number']}", {"state": state, "body": body})
                # One deterministic evidence update instead of an unbounded comment on every retry.
                actions.append({"action": "updated", "number": issue["number"]})
            db.execute(
                "update dq_incidents set issue_number=?,issue_url=? where incident_key=?",
                [issue["number"], issue["html_url"], incident["incident_key"]],
            )
        db.commit()
        return actions
