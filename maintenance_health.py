"""Report GitHub Actions and OpenSSF Scorecard health for RecoverInvariant."""
import argparse
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPOSITORY = "Parsa-Emami/recover-invariant"
GITHUB = f"https://github.com/{REPOSITORY}"
GITHUB_API = f"https://api.github.com/repos/{REPOSITORY}"
SCORECARD = f"https://api.scorecard.dev/projects/github.com/{REPOSITORY}"
SHA = re.compile(r"[0-9a-f]{40}")
WORKFLOWS = {
    "ci.yml": "Tests, dependencies and secrets",
    "codeql.yml": "CodeQL",
    "r12-benchmark.yml": "Performance regression",
    "r13-reproduction.yml": "Clean checkout",
    "r14-docs.yml": "Documentation",
    "r16-readiness.yml": "Compatibility and release blockers",
    "release.yml": "Source verification and attestation",
    "scorecard.yml": "OpenSSF Scorecard workflow",
}
RECURRING = ("ci.yml", "codeql.yml", "scorecard.yml")
MAX_AGE = timedelta(days=8)
MAX_PENDING = timedelta(minutes=90)


@dataclass(frozen=True)
class Signal:
    name: str
    state: str
    evidence: str


def read_json(url, token=None):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "RecoverInvariant-R18"})
    if token:
        # Keep the repository token on the original GitHub API request.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def timestamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def latest_run(workflow, event, read, commit=None):
    query = {"branch": "main", "event": event, "per_page": 1}
    if commit:
        query["head_sha"] = commit
    runs = read(f"{GITHUB_API}/actions/workflows/{workflow}/runs?{urlencode(query)}")["workflow_runs"]
    if not isinstance(runs, list) or len(runs) > 1:
        raise ValueError("unexpected workflow response")
    if not runs:
        return None
    run = runs[0]
    if (run["head_branch"] != "main" or run["event"] != event or
            not SHA.fullmatch(run["head_sha"]) or (commit and run["head_sha"] != commit) or
            type(run["id"]) is not int or run["id"] < 1):
        raise ValueError("unexpected workflow identity")
    return run


def workflow_signal(name, run, now, recurring=False):
    if run is None:
        return Signal(name, "action required", "No matching workflow run.")
    created = timestamp(run["created_at"])
    updated = timestamp(run["updated_at"])
    link = f"[Run {run['id']}]({GITHUB}/actions/runs/{run['id']})"
    evidence = f"{link}, {run['event']}, {created:%Y-%m-%d %H:%M} UTC"
    if recurring and now - created > MAX_AGE:
        return Signal(name, "action required", f"{evidence}, older than 8 days.")
    if run["status"] == "completed":
        conclusion = run["conclusion"]
        if conclusion == "success":
            return Signal(name, "healthy", evidence)
        return Signal(name, "action required", f"{evidence}, completed without success.")
    if run["status"] not in {"queued", "in_progress", "requested", "waiting", "pending"}:
        raise ValueError("unexpected workflow status")
    if now - updated > MAX_PENDING:
        return Signal(name, "action required", f"{evidence}, waiting over 90 minutes since last update.")
    return Signal(name, "pending", evidence)


def scorecard_signal(report, now):
    name = "Published OpenSSF Scorecard score"
    repo = report["repo"]
    score = report["score"]
    commit = repo["commit"]
    date = timestamp(report["date"])
    if (repo["name"].casefold() != f"github.com/{REPOSITORY}".casefold() or not SHA.fullmatch(commit) or
            type(score) not in {int, float} or not 0 <= score <= 10 or date > now + timedelta(minutes=5)):
        raise ValueError("unexpected Scorecard result")
    link = f"[{commit[:12]}]({GITHUB}/commit/{commit})"
    evidence = f"{score:g}/10 for {link}, {date:%Y-%m-%d %H:%M} UTC"
    if now - date > MAX_AGE:
        return Signal(name, "action required", f"{evidence}, older than 8 days.")
    return Signal(name, "healthy", evidence)


def unavailable(name, error):
    detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
    return Signal(name, "action required", f"Evidence unavailable ({detail}).")


def collect(commit, now, github_read, scorecard_read):
    signals = []
    errors = (OSError, KeyError, ValueError, TypeError, AttributeError)
    for workflow, name in WORKFLOWS.items():
        try:
            push = latest_run(workflow, "push", github_read, commit)
            signals.append(workflow_signal(name, push, now))
        except errors as error:
            signals.append(unavailable(name, error))
            push = None
        if workflow in RECURRING:
            recurring_name = f"{name} (recurring)"
            try:
                scheduled = latest_run(workflow, "schedule", github_read)
                candidates = [run for run in (push, scheduled) if run is not None]
                latest = max(candidates, key=lambda run: timestamp(run["created_at"]), default=None)
                signals.append(workflow_signal(recurring_name, latest, now, recurring=True))
            except errors as error:
                signals.append(unavailable(recurring_name, error))
    try:
        signals.append(scorecard_signal(scorecard_read(SCORECARD), now))
    except errors as error:
        signals.append(unavailable("Published OpenSSF Scorecard score", error))
    return signals


def summary(commit, signals):
    rows = [f"## Maintenance health for `{commit}`", "",
            "| Signal | State | Evidence |", "| --- | --- | --- |"]
    rows.extend(f"| {signal.name} | {signal.state} | {signal.evidence} |" for signal in signals)
    return "\n".join(rows) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("commit", help="Exact main commit to check for push workflow coverage")
    args = parser.parse_args()
    if not SHA.fullmatch(args.commit):
        parser.error("expected a full lowercase Git commit SHA")
    token = os.environ.get("GH_TOKEN")
    signals = collect(args.commit, datetime.now(timezone.utc),
                      lambda url: read_json(url, token), read_json)
    report = summary(args.commit, signals)
    print(report, end="")
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a", encoding="utf-8") as output:
            output.write(report)
    return int(any(signal.state == "action required" for signal in signals))


if __name__ == "__main__":
    raise SystemExit(main())
