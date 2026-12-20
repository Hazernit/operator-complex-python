"""Reconcile native GitHub Issues. Writes require --apply. See docs/ISSUE_MANAGEMENT.md."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote

REPO = "Hazernit/operator-complex-python"
ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ("v0.5", "v0.6", "v0.7", "v0.8", "v0.9", "v1.0")
ACTIVE = {"Todo", "In progress", "In review"}
LABELS = {"Backlog": "status:backlog", "Todo": "status:todo",
          "In progress": "status:in-progress", "In review": "status:review", "Done": "status:done"}
COLORS = {"P0": "B60205", "P1": "D95F02", "P2": "F9C513", "P3": "8C98A5",
          "status:backlog": "CFD8E3", "status:todo": "0969DA", "status:in-progress": "FFE08A",
          "status:review": "8250DF", "status:done": "1A7F37", "status:blocked": "9F1239",
          "pool:active": "B6E3FF", "pool:backlog": "EAEFF5", "stage:0.9": "D4C5F9"}
MANAGED = set(LABELS.values()) | {"pool:active", "pool:backlog"}
LIMIT = 20
ACTIVE_RANK = {"Backlog": -1, "Todo": 0, "In progress": 1, "In review": 2}


class Api:
    """Use gh's credential store locally and the job's scoped token in Actions."""

    def __init__(self, apply=False):
        self.apply = apply
        self.last_write = 0.0

    def request(self, path, method="GET", **data):
        if method != "GET":
            if not self.apply:
                raise RuntimeError("Attempted mutation during dry-run")
            time.sleep(max(0, self.last_write + 1 - time.monotonic()))
            self.last_write = time.monotonic()
        command = ["gh", "api", "--hostname", "github.com", "-H",
                   "X-GitHub-Api-Version: 2026-03-10", "-X", method, f"repos/{REPO}/{path}"]
        if data:
            command.extend(["--input", "-"])
        result = subprocess.run(command, input=json.dumps(data) if data else None,
                                capture_output=True, text=True, timeout=60, check=False)
        if result.returncode:
            # A write can succeed before transport failure. Re-read on the next run.
            raise RuntimeError(f"{method} {path}: {result.stderr.strip()[:300]}")
        return json.loads(result.stdout) if result.stdout else None

    def listing(self, path):
        page = 1
        while True:
            sep = "&" if "?" in path else "?"
            rows = self.request(f"{path}{sep}per_page=100&page={page}")
            if not isinstance(rows, list):
                raise ValueError(f"Invalid page: {path}")
            yield from rows
            if len(rows) < 100:
                return
            page += 1


def labels(issue):
    return {entry["name"] for entry in issue["labels"]}


def native(issue):
    return (issue.get("status") or {}).get("name")


def target(issue):
    stages = [x.removeprefix("stage:") for x in labels(issue) if x.startswith("stage:")]
    if len(stages) != 1:
        raise ValueError(f"#{issue['number']} needs one stage")
    value = {"ongoing": "Ongoing", "research": "Research"}.get(stages[0], "v" + stages[0])
    if value not in (*VERSIONS, "Research", "Ongoing"):
        raise ValueError(f"Unknown stage for #{issue['number']}")
    return value


def priority(issue):
    values = labels(issue) & {"P0", "P1", "P2", "P3"}
    if len(values) != 1:
        raise ValueError(f"#{issue['number']} needs one priority")
    return next(iter(values))


def desired_labels(status):
    if status == "Done":
        return {LABELS[status]}
    return {LABELS[status], "pool:active" if status in ACTIVE else "pool:backlog"}


def initial_status(issue):
    tags = labels(issue) & MANAGED
    for status in ACTIVE | {"Backlog"}:
        if tags == desired_labels(status):
            if native(issue) not in (None, "Backlog", status):
                raise ValueError(f"#{issue['number']} native status changed, inspect before migration")
            return status
    raise ValueError(f"#{issue['number']} inconsistent pool/status labels")


def setup(api):
    existing = {x["name"]: x for x in api.listing("labels")}
    for name, color in COLORS.items():
        if name not in existing:
            print("Create label", name, color)
            if api.apply:
                api.request("labels", "POST", name=name, color=color)
        elif existing[name]["color"].upper() != color:
            print("Color", name, color)
            if api.apply:
                api.request("labels/" + quote(name, safe=""), "PATCH", color=color)
    milestones = {x["title"]: x for x in api.listing("milestones?state=all")}
    for version in VERSIONS:
        if version in milestones:
            continue
        print("Create milestone", version)
        if api.apply:
            milestones[version] = api.request("milestones", "POST", title=version)
    return milestones


def update(api, issue, status, milestones, *, policy=None):
    number = issue["number"]
    path = f"issues/{number}"
    patch = {}
    if issue["state"] == "closed" and (status != "Done" or native(issue) != status):
        raise ValueError(f"#{number}: refusing to change a closed issue")
    if native(issue) != status:
        patch["status"] = status
    version = target(issue) if issue["state"] == "open" else None
    current = (issue["milestone"] or {}).get("title") if version else None
    if version in VERSIONS and current != version:
        if current:
            raise ValueError(f"#{number}: stage conflicts with assigned milestone {current}")
        milestone = milestones.get(version)
        if api.apply and (not milestone or milestone["state"] != "open"):
            raise ValueError(f"#{number}: milestone {version} unavailable")
        patch["milestone"] = milestone["number"] if milestone else version
    elif version not in VERSIONS and current:
        raise ValueError(f"#{number}: unexpected milestone for {version}")
    old = labels(issue) & MANAGED
    want = desired_labels(status)
    if patch or old != want:
        print(f"#{number}", patch, "add", sorted(want-old), "remove", sorted(old-want), flush=True)
        if not api.apply:
            return
        fresh = api.request(path)
        keys = ("updated_at", "state", "state_reason", "status", "node_id", "body",
                "issue_dependencies_summary", "sub_issues_summary")
        # A previous change in this batch can change the milestone's counters.
        if (any(fresh.get(k) != issue.get(k) for k in keys) or labels(fresh) != labels(issue)
                or {a["login"] for a in fresh.get("assignees", [])} !=
                   {a["login"] for a in issue.get("assignees", [])}
                or (fresh.get("milestone") or {}).get("number") !=
                   (issue.get("milestone") or {}).get("number")):
            raise RuntimeError(f"#{number} changed concurrently. Re-run after inspection.")
        if policy and patch.get("status") in ACTIVE | {"Done"}:
            deps = {n: api.request(f"issues/{n}") for n in
                    policy["dependencies"].get(str(number), [])}
            if not clear_dependencies(fresh, deps, policy) or (
                    status == "Done" and not accept_allowed(fresh, deps, policy)):
                raise RuntimeError(f"#{number}: acceptance or dependencies changed")
        if patch:
            fresh = api.request(path, "PATCH", **patch)
            if native(fresh) != status or ("milestone" in patch and
                                           (fresh["milestone"] or {}).get("title") != version):
                raise RuntimeError(f"GitHub ignored changes to #{number}")
        # Never replace the full label collection. Preserve concurrent unrelated edits.
        if want-old:
            api.request(path + "/labels", "POST", labels=sorted(want-old))
        for name in sorted(old-want):
            api.request(path + "/labels/" + quote(name, safe=""), "DELETE")


def read_issues(api):
    return {i["number"]: i for i in api.listing("issues?state=all&sort=created&direction=asc")
            if "pull_request" not in i}


def bootstrap(api, issues, policy):
    plan = {}
    for number, issue in issues.items():
        if issue["state"] != "open":
            continue
        priority(issue)
        target(issue)
        status = initial_status(issue)
        if status in ACTIVE and ("status:blocked" in labels(issue) or
                                 not clear_dependencies(issue, issues, policy)):
            raise ValueError(f"#{number}: dependency or hold during bootstrap")
        if "requires-approval" in labels(issue) and status != "Backlog" and not (
                number in policy["approval_review"] and status == "In review"):
            raise ValueError(f"Approval missing for #{number}")
        plan[number] = status
    print("Initial distribution", Counter(plan.values()))
    if sum(s in ACTIVE for s in plan.values()) > LIMIT:
        raise ValueError("Pool exceeds limit. Review before migration.")
    milestones = setup(api)
    for n in sorted(plan, key=lambda x: (plan[x] not in ACTIVE, x)):
        update(api, issues[n], plan[n], milestones, policy=policy)
    if api.apply:
        after = read_issues(api)
        for n, status in plan.items():
            row = after[n]
            milestone = (row["milestone"] or {}).get("title")
            if (row["state"] != "open" or native(row) != status or
                    milestone != (target(row) if target(row) in VERSIONS else None) or
                    desired_labels(status) != labels(row) & MANAGED):
                raise RuntimeError(f"#{n} failed post-migration verification")
        print("Verified", len(plan), "open issues")


def released_stages(releases, milestones):
    """Advance only one stage per accepted stable release + closed milestone."""
    ready = set()
    for release in releases:
        if release["draft"] or release["prerelease"] or not release["published_at"]:
            continue
        tag = release["tag_name"]
        match = re.fullmatch(r"(v\d+\.\d+)(?:\.\d+)?", tag)
        if not match or re.search(r"dev|nightly|alpha|beta|preview|candidate|\brc\d*", release.get("name") or "", re.I):
            continue
        version = match[1]
        milestone = milestones.get(version)
        if (version in VERSIONS[:-1] and milestone and milestone["state"] == "closed"
                and milestone["open_issues"] == 0 and all(
                    milestones.get(v, {}).get("state") == "closed"
                    for v in VERSIONS[:VERSIONS.index(version)])):
            ready.add(VERSIONS[VERSIONS.index(version) + 1])
    return ready


def clear_dependencies(row, issues, policy):
    summary = row.get("issue_dependencies_summary")
    if summary is None or summary.get("blocked_by") != 0:
        return False
    for n in policy["dependencies"].get(str(row["number"]), []):
        dep = issues.get(n)
        if (not dep or dep["state"] != "closed" or dep["state_reason"] != "completed"
                or (labels(dep) & MANAGED and "status:done" not in labels(dep))):
            return False
    return True


def work_signals(pulls, issues):
    """An explicit partial-PR marker is safer than GitHub auto-closing links."""
    result = {}
    for pr in pulls:
        if (pr["state"] != "open" or pr["base"]["ref"] != "main" or
                (pr["head"]["repo"] or {}).get("full_name") != REPO):
            continue
        match = re.fullmatch(r"Work: #([1-9][0-9]{0,8})", (pr["body"] or "").strip().split("\n")[0].strip())
        if not match or re.search(
                r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s*(?:[\w.-]+/[\w.-]+)?#\d+",
                pr["body"]):
            continue
        n = int(match[1])
        issue = issues.get(n)
        if not issue or pr["user"]["login"] not in {x["login"] for x in issue["assignees"]}:
            continue
        if pr["draft"]:
            result.setdefault(n, "In progress")
        else:
            result[n] = "In review"
    return result


def accept_allowed(row, issues, policy):
    summary = row.get("sub_issues_summary") or {}
    return (row["state"] == "open" and native(row) == "In review"
            and "pool:active" in labels(row) and "pool:backlog" not in labels(row)
            and not labels(row).intersection({"requires-approval", "status:blocked", "stage:ongoing"})
            and clear_dependencies(row, issues, policy)
            and "total" in summary and summary["total"] == summary.get("completed")
            and not re.search(r"(?m)^\s*(?:[-*+]|\d+\.)\s+\[\s\]", row.get("body") or ""))


def plan_changes(issues, policy, milestones, released, signals, *, accept=None, activate=None):
    """Use a fresh snapshot, never replay a webhook's old state."""
    result, waiting = {}, []
    active_count = 0
    for n, row in issues.items():
        tags, status = labels(row), native(row)
        if not tags.intersection(MANAGED) and not any(x.startswith("stage:") for x in tags):
            active_count += int(row["state"] == "open" and status in ACTIVE)
            continue
        if row["state"] == "closed":
            # Never migrate old closures, duplicates or abandoned work.
            if status == "Done" and row["state_reason"] == "completed" and tags & MANAGED:
                if "status:done" not in tags:
                    print(f"UNVERIFIED #{n} closed outside acceptance. Check criteria before marking status:done.")
                    continue
                try:
                    priority(row)
                    target(row)
                except ValueError as exc:
                    print("UNVERIFIED", exc)
                    continue
                result[n] = "Done"
            continue
        if status not in ACTIVE | {"Backlog"}:
            print(f"UNVERIFIED #{n} unsupported native status")
            continue
        try:
            version, rank = target(row), priority(row)
        except ValueError as exc:
            print("UNVERIFIED", exc)
            active_count += int(status in ACTIVE)
            continue
        if (row.get("issue_dependencies_summary") or {}).get("blocked_by") is None:
            raise RuntimeError(f"#{n} missing GitHub dependency summary")
        blocked = "status:blocked" in tags or not clear_dependencies(row, issues, policy)
        # Assignment can reset a native Issue to Todo even though a reviewer has
        # retained status:review. A native downgrade is not proof of intent.
        # Preserve evidence and count such a card against capacity. Explicit
        # holds, approval rules and an assigned partial PR remain authoritative.
        prior = [s for s in ACTIVE if LABELS[s] in tags]
        uncertain = ("pool:active" in tags and
                     (status == "Backlog" or len(prior) > 1 or
                      any(ACTIVE_RANK[s] > ACTIVE_RANK[status] for s in prior)))
        if (n not in (accept, activate) and uncertain and (n not in signals or status == "Backlog")
                and "status:blocked" not in tags and "requires-approval" not in tags):
            print(f"MANUAL #{n}: native {status}, active labels {sorted(prior)}; preserve progress until reviewed")
            active_count += 1
            continue
        if (n not in (accept, activate) and blocked and status in ACTIVE
                and "pool:active" in tags and "status:blocked" not in tags
                and "requires-approval" not in tags):
            print(f"MANUAL #{n}: active work has unresolved dependencies; preserve status pending Lead review")
            active_count += 1
            continue
        approval = "requires-approval" in tags
        review_only = approval and n in policy["approval_review"] and status == "In review"
        if n == accept:
            if not accept_allowed(row, issues, policy):
                raise ValueError(f"#{n} not ready for acceptance")
            status = "Done"
        elif blocked or (approval and not review_only):
            status = "Backlog"
        elif review_only:
            pass
        elif "pool:backlog" in tags or status == "Backlog":
            # Assignment and linked PRs can set a native status regardless of the release.
            # Only the Lead or the release gate may admit work from the queue.
            status = "Backlog"
            if n == activate:
                if not row["assignees"]:
                    raise ValueError("Assign the work before activating it")
                status = "Todo"
            elif (n not in policy["manual_only"] and str(n) in policy["dependencies"]
                  and row["assignees"] and version in released
                  and (row["milestone"] or {}).get("title") == version
                  and milestones.get(version, {}).get("state") == "open"):
                waiting.append((rank, n))
        elif n in signals and status in ACTIVE:
            status = signals[n]
        result[n] = status
        active_count += int(status in ACTIVE)
    if accept and (result.get(accept) != "Done" or issues[accept]["state"] != "open"):
        raise ValueError("Only an open managed Issue can be accepted")
    if activate and (result.get(activate) != "Todo" or active_count > LIMIT):
        raise ValueError("Cannot activate this issue. Check approval, blockers and capacity.")
    if active_count > LIMIT:
        print(f"WARNING: {active_count} active. Team Lead must review the pool.")
    for _, n in sorted(waiting)[:max(0, LIMIT - active_count)]:
        result[n] = "Todo"
    return result


def verify(issues, plan):
    for n, status in plan.items():
        row = issues[n]
        expected = "closed" if status == "Done" else "open"
        if (row["state"] != expected or native(row) != status
                or labels(row) & MANAGED != desired_labels(status)):
            raise RuntimeError(f"#{n} changed during reconciliation. Recheck before retrying.")


def reconcile(api, policy, args):
    available = {s["name"]: s["category"] for s in api.request("planning-statuses")}
    expected = {"Todo": "planned", "In progress": "started", "In review": "started",
                "Backlog": "backlog", "Done": "completed"}
    if any(available.get(k) != v for k, v in expected.items()):
        raise RuntimeError("Unexpected repository planning statuses")
    issues = read_issues(api)
    if args.bootstrap:
        bootstrap(api, issues, policy)
        return
    milestones = {x["title"]: x for x in api.listing("milestones?state=all")}
    releases = api.listing("releases") if any(m["state"] == "closed" for m in milestones.values()) else []
    released = released_stages(releases, milestones)
    signals = work_signals(api.listing("pulls?state=open&base=main"), issues)
    plan = plan_changes(issues, policy, milestones, released, signals,
                        accept=args.accept, activate=args.activate)
    # An explicit acceptance/admission approves only that Issue, not every
    # unrelated difference found during repository reconciliation.
    selected = args.accept if args.accept is not None else args.activate
    if selected is not None:
        if args.activate is not None:
            current_active = sum(
                row["state"] == "open" and n != selected and
                (native(row) in ACTIVE or "pool:active" in labels(row))
                for n, row in issues.items())
            if current_active >= LIMIT:
                raise ValueError("Current active pool is full; do not rely on unapproved demotions")
        plan = {selected: plan[selected]}
    print("APPLY" if api.apply else "DRY-RUN", Counter(plan.values()), "released targets", sorted(released))
    # Finish or demote before filling a slot, so a failed run cannot oversubscribe.
    for n, status in sorted(plan.items(), key=lambda item: (item[1] in ACTIVE, item[0])):
        update(api, issues[n], status, milestones, policy=policy)
    if api.apply:
        issues = read_issues(api)
        verify(issues, plan)
    if args.board:
        if __package__:
            from .setup_development_board import sync_board
        else:
            from setup_development_board import sync_board
        rows = []
        for n, status in plan.items():
            row = issues[n]
            if status == "Backlog" and "status:blocked" in labels(row):
                status = "Blocked"
            rows.append(dict(number=n, node_id=row["node_id"], priority=priority(row),
                             target=target(row), status=status, state="closed" if status == "Done" else "open",
                             state_reason="completed" if status == "Done" else None))
        sync_board(rows, apply=api.apply)
    else:
        print("Board API disabled. Use native Project status sync or --board with project access.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    exclusive = parser.add_mutually_exclusive_group()
    exclusive.add_argument("--bootstrap", action="store_true", help="Initial label migration only")
    exclusive.add_argument("--activate", type=int, help="Team Lead: admit a specific issue")
    exclusive.add_argument("--accept", type=int, help="Team Lead: confirm ALL criteria and close an issue")
    parser.add_argument("--board", action="store_true", help="Also reconcile Project fields")
    args = parser.parse_args()
    if args.bootstrap and args.board:
        parser.error("Import the Project after verifying native statuses")
    decision = args.accept is not None or args.activate is not None
    if decision and (args.accept if args.accept is not None else args.activate) < 1:
        parser.error("Invalid issue number")
    if os.environ.get("GITHUB_ACTIONS"):
        event = os.environ.get("GITHUB_EVENT_NAME")
        ref = os.environ.get("GITHUB_REF", "")
        repo_ok = os.environ.get("GITHUB_REPOSITORY") == REPO
        owner = (repo_ok and ref == "refs/heads/main" and event == "workflow_dispatch"
                 and os.environ.get("GITHUB_ACTOR") == "Hazernit"
                 and os.environ.get("GITHUB_TRIGGERING_ACTOR") == "Hazernit"
                 and os.environ.get("GITHUB_RUN_ATTEMPT") == "1")
        if decision and not owner:
            parser.error("Manual decisions are reserved for the Team Lead")
        auto = (repo_ok and os.environ.get("ISSUE_AUTOMATION_AUTO_APPLY") == "true"
                and ((event in {"issues", "milestone", "schedule"} and ref == "refs/heads/main")
                     or (event == "release" and re.fullmatch(r"refs/tags/v\d+\.\d+(?:\.\d+)?", ref))))
        if args.apply and (os.environ.get("ISSUE_AUTOMATION_PAUSED") == "true" or not (owner or auto)):
            parser.error("Writes are paused or require an explicit owner dispatch / automatic opt-in")
        if args.apply and args.bootstrap:
            parser.error("Bootstrap is a local owner-only operation")
    elif args.apply or decision:
        owner = subprocess.check_output(["gh", "api", "--hostname", "github.com", "user",
                                         "--jq", ".login"], text=True, timeout=30).strip() == "Hazernit"
        if not owner:
            parser.error("Writes and manual decisions are reserved for the Team Lead")
    config = json.loads((ROOT / ".github/issue-policy.json").read_text(encoding="utf-8"))
    reconcile(Api(args.apply), config, args)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"ERROR: {error}")
