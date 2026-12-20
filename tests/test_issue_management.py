"""Offline behavior of the Issue migration, admission and acceptance gates."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from graphlib import TopologicalSorter
from io import StringIO
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import unquote

from scripts import issue_management as im


POLICY = {"dependencies": {"9": [8], "10": [], "11": [], "12": []},
          "manual_only": [12], "approval_review": [117]}
MILESTONES = {"v0.5": {"title": "v0.5", "number": 5, "state": "closed", "open_issues": 0},
              "v0.6": {"title": "v0.6", "number": 6, "state": "open", "open_issues": 5}}
RELEASE = {"tag_name": "v0.5.1", "draft": False, "prerelease": False,
           "name": "Stable 0.5.1", "published_at": "2026-12-01T10:00:00Z"}
PR = {"body": "Work: #10\r\n\r\nPartial change", "state": "open", "draft": True,
      "user": {"login": "dev"}, "base": {"ref": "main"}, "head": {"repo": {"full_name": im.REPO}}}


def issue(n, status="Backlog", *extra, rank="P1", stage="0.6", **changes):
    names = {rank, "stage:" + stage, "unrelated", *im.desired_labels(status), *extra}
    closed = status == "Done"
    return dict({"number": n, "node_id": f"I_{n}", "updated_at": "2026-12-01T11:00:00Z",
                 "status": {"name": status}, "state": "closed" if closed else "open",
                 "state_reason": "completed" if closed else None, "body": "- [x] Tested",
                 "labels": [{"name": x} for x in sorted(names)], "assignees": [{"login": "dev"}],
                 "milestone": MILESTONES.get("v" + stage),
                 "sub_issues_summary": {"total": 2, "completed": 2},
                 "issue_dependencies_summary": {"blocked_by": 0, "total_blocked_by": 0}}, **changes)


def plan(*rows, released=(), signals=None, **options):
    return im.plan_changes({r["number"]: r for r in rows}, POLICY, MILESTONES,
                           set(released), signals or {}, **options)


class PolicyTest(unittest.TestCase):
    def test_policy_graph_is_acyclic_and_uses_integer_issue_ids(self):
        data = json.loads((im.ROOT / ".github/issue-policy.json").read_text(encoding="utf-8"))
        graph = {int(k): values for k, values in data["dependencies"].items()}
        self.assertTrue(graph)
        for key, values in graph.items():
            self.assertGreater(key, 0)
            self.assertEqual(len(values), len(set(values)))
            self.assertTrue(all(isinstance(n, int) and n > 0 for n in values))
        tuple(TopologicalSorter(graph).static_order())
        self.assertLessEqual(set(data["manual_only"]), graph.keys())

    def test_migration_requires_one_matching_status_and_pool(self):
        for status in ("Backlog", "Todo", "In progress", "In review"):
            row = issue(10, status)
            row["status"] = None
            self.assertEqual(im.initial_status(row), status)
        for row in (issue(10, "Todo", "pool:backlog"), issue(10, "Todo", "status:review"),
                    dict(issue(10, "Todo"), status={"name": "In progress"})):
            with self.assertRaises(ValueError):
                im.initial_status(row)
        with self.assertRaises(ValueError):
            im.target(issue(10, "Todo", "stage:0.7"))
        with self.assertRaises(ValueError):
            im.priority(issue(10, "Todo", "P0"))

    def test_accept_only_after_explicit_confirmation(self):
        row = issue(10, "In review")
        self.assertEqual(plan(row)[10], "In review")
        self.assertEqual(plan(row, accept=10)[10], "Done")
        for invalid in (issue(10, "Todo"), issue(10, "Done"), issue(10, "In review", "requires-approval"),
                        issue(10, "In review", "status:blocked"), issue(10, "In review", stage="ongoing"),
                        issue(10, "In review", "pool:backlog"),
                        dict(row, body="Checked\n  - [ ] Still pending"),
                        dict(row, body="1. [ ] Pending"), dict(row, sub_issues_summary=None),
                        dict(row, sub_issues_summary={"completed": 1, "total": 2}),
                        dict(row, issue_dependencies_summary={"blocked_by": 1})):
            with self.subTest(row=invalid), self.assertRaises(ValueError):
                plan(invalid, accept=10)

    def test_approval_is_not_implied_by_pr_assignment_or_release(self):
        review = issue(117, "In review", "requires-approval")
        blocked = issue(10, "Todo", "requires-approval")
        self.assertEqual(plan(review, blocked, signals={10: "In review"}, released=["v0.6"]),
                         {117: "In review", 10: "Backlog"})
        for row in (blocked, issue(10, "Backlog", "status:blocked"), issue(10, assignees=[])):
            with self.assertRaises(ValueError):
                plan(row, activate=10)
        with self.assertRaises(ValueError):
            plan(review, accept=117)
        self.assertEqual(plan(issue(12), activate=12)[12], "Todo")

    def test_stable_release_needs_matching_closed_and_empty_milestone(self):
        self.assertEqual(im.released_stages([RELEASE, RELEASE], MILESTONES), {"v0.6"})
        for invalid in ({"draft": True}, {"prerelease": True}, {"published_at": None},
                        {"tag_name": "v0.5-dev"}, {"tag_name": "v0.5.0-rc.1"}, {"name": "Desktop DEV"},
                        {"name": "Beta"}, {"name": "Nightly"}, {"tag_name": "v1.0"}):
            with self.subTest(invalid=invalid):
                self.assertFalse(im.released_stages([dict(RELEASE, **invalid)], MILESTONES))
        for milestone in ({"state": "open", "open_issues": 0}, {"state": "closed", "open_issues": 1}):
            self.assertFalse(im.released_stages([RELEASE], {"v0.5": milestone}))

    def test_dependencies_must_be_visible_and_completed(self):
        for dep in ([], [issue(8, "In review")], [issue(8, "Done", state_reason="duplicate")],
                    [issue(8, "Done", state_reason="not_planned")]):
            self.assertEqual(plan(issue(9), *dep, released=["v0.6"])[9], "Backlog")
        self.assertEqual(plan(issue(9), issue(8, "Done"), released=["v0.6"])[9], "Todo")
        row = issue(10, issue_dependencies_summary={"blocked_by": 1})
        self.assertEqual(plan(row, released=["v0.6"])[10], "Backlog")
        for summary in (None, {}):
            with self.assertRaises(RuntimeError):
                plan(issue(10, issue_dependencies_summary=summary), released=["v0.6"])

    def test_stage_gate_requires_explicit_policy_milestone_and_owner(self):
        rows = [issue(10, assignees=[]), issue(11, milestone=None), issue(12), issue(13),
                issue(14, stage="research"), issue(15, stage="ongoing")]
        self.assertEqual(set(plan(*rows, released=["v0.6"]).values()), {"Backlog"})
        self.assertEqual(plan(issue(10), released=["v0.7"])[10], "Backlog")
        assigned = dict(issue(10), status={"name": "Todo"})
        self.assertEqual(plan(assigned, signals={10: "In review"})[10], "Backlog")

    def test_cap_uses_priority_and_manual_admission_cannot_overflow(self):
        active = [issue(n, "Todo") for n in range(200, 200 + im.LIMIT - 1)]
        selected = plan(*active, issue(10, rank="P3"), issue(11, rank="P0"), released=["v0.6"])
        self.assertEqual((selected[10], selected[11]), ("Backlog", "Todo"))
        self.assertEqual(sum(s in im.ACTIVE for s in selected.values()), im.LIMIT)
        unmanaged = issue(99, "In progress", labels=[])
        self.assertEqual(plan(*active, unmanaged, issue(10), released=["v0.6"])[10], "Backlog")
        with self.assertRaises(ValueError):
            plan(*active, issue(11, "In review"), issue(10), activate=10)
        with redirect_stdout(StringIO()), self.assertRaises(ValueError):
            rows = active + [issue(11, "Todo"), issue(10, "In progress")]
            im.bootstrap(None, {row["number"]: row for row in rows}, POLICY)

    def test_work_requires_assigned_author_main_and_explicit_first_line(self):
        row = issue(10, "Todo")
        ready = dict(PR, draft=False)
        self.assertEqual(im.work_signals([PR], {10: row}), {10: "In progress"})
        self.assertEqual(plan(issue(10, "In review"), signals=im.work_signals([PR], {10: row})),
                         {10: "In progress"})
        for pulls in ([PR, ready], [ready, PR]):
            signals = im.work_signals(pulls, {10: row})
            self.assertEqual(plan(row, signals=signals), {10: "In review"})
        for change in ({"head": {"repo": None}}, {"head": {"repo": {"full_name": "dev/fork"}}},
                       {"base": {"ref": "other"}}, {"state": "closed", "merged": True},
                       {"user": {"login": "stranger"}}, {"body": "Refs #10\nWork: #10"},
                       {"body": "Work: #10\nFixes #10"}, {"body": "Work: #10\nRESOLVED: org/repo#10"},
                       {"body": "Closes #10"}, {"body": "Work: #10 #11"}, {"body": None}):
            with self.subTest(change=change):
                self.assertFalse(im.work_signals([dict(PR, **change)], {10: row}))

    def test_ambiguous_active_status_never_erases_progress(self):
        for old, current in (("In review", "Todo"), ("In progress", "Todo"),
                             ("In review", "Backlog"), ("Todo", "Backlog")):
            with self.subTest(old=old, current=current):
                row = dict(issue(10, old), status={"name": current})
                self.assertNotIn(10, plan(row))
        row = dict(issue(10, "Todo"), status={"name": "In progress"})
        self.assertEqual(plan(row)[10], "In progress")
        row = dict(issue(10, "In review", "status:blocked"), status={"name": "Todo"})
        self.assertEqual(plan(row)[10], "Backlog")

    def test_active_dependency_change_preserves_status_and_capacity(self):
        row = issue(9, "In review")
        held = [issue(n, "Todo") for n in range(200, 200 + im.LIMIT - 1)]
        selected = plan(row, *held, issue(10), released=["v0.6"])
        self.assertNotIn(9, selected)
        self.assertEqual(selected[10], "Backlog")

    def test_actions_writes_require_explicit_owner_or_auto_opt_in(self):
        automatic = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "schedule",
                     "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": im.REPO,
                     "GITHUB_RUN_ATTEMPT": "1"}
        with patch.object(im, "reconcile") as run, redirect_stderr(StringIO()):
            for env in (automatic, dict(automatic, ISSUE_AUTOMATION_AUTO_APPLY="false"),
                        dict(automatic, ISSUE_AUTOMATION_AUTO_APPLY="true", ISSUE_AUTOMATION_PAUSED="true"),
                        dict(automatic, ISSUE_AUTOMATION_AUTO_APPLY="true", GITHUB_EVENT_NAME="pull_request"),
                        dict(automatic, ISSUE_AUTOMATION_AUTO_APPLY="true", GITHUB_REF="refs/heads/other"),
                        dict(automatic, GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_ACTOR="stranger",
                             GITHUB_TRIGGERING_ACTOR="stranger")):
                with (patch.dict(os.environ, env, clear=True), patch("sys.argv", ["issues", "--apply"]),
                      self.assertRaises(SystemExit)):
                    im.main()
            run.assert_not_called()
            with (patch.dict(os.environ, dict(automatic, ISSUE_AUTOMATION_AUTO_APPLY="true"), clear=True),
                  patch("sys.argv", ["issues", "--apply"])):
                im.main()
            self.assertTrue(run.call_args.args[0].apply)
            with (patch.dict(os.environ, automatic, clear=True), patch("sys.argv", ["issues", "--dry-run"])):
                im.main()
            self.assertFalse(run.call_args.args[0].apply)

    def test_never_reopen_duplicate_or_abandoned_work(self):
        old = [issue(30, "Done", state_reason="duplicate"), issue(31, "Done", state_reason="not_planned"),
               dict(issue(32, "Done"), status=None)]
        self.assertFalse(plan(*old))
        for item in old:
            with self.assertRaises(ValueError):
                plan(item, activate=item["number"])

    def test_cli_rejects_non_lead_and_non_dispatch_decisions(self):
        env = {"GITHUB_ACTIONS": "true", "GITHUB_ACTOR": "Hazernit", "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_TRIGGERING_ACTOR": "Hazernit",
               "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": im.REPO,
               "GITHUB_RUN_ATTEMPT": "1"}
        with patch.object(im, "reconcile") as run, redirect_stderr(StringIO()):
            for option in ("--activate", "--accept"):
                for key in env.keys() - {"GITHUB_ACTIONS"}:
                    with (self.subTest(option=option, key=key),
                          patch.dict(os.environ, dict(env, **{key: "x"}), clear=True),
                          patch("sys.argv", ["issues", option, "10", "--apply"]),
                          self.assertRaises(SystemExit)):
                        im.main()
            run.assert_not_called()
            with (patch.dict(os.environ, env, clear=True), patch("sys.argv", ["issues", "--accept", "10"])):
                im.main()
            self.assertFalse(run.call_args.args[0].apply)
            self.assertEqual(run.call_args.args[2].accept, 10)


class Repository(im.Api):
    """Stateful REST fixture with independent reads and a mutation log."""

    def __init__(self, rows, *, apply=True):
        super().__init__(apply=apply)
        self.rows = {r["number"]: deepcopy(r) for r in rows}
        self.milestones = deepcopy(MILESTONES)
        self.pulls = []
        self.writes = []
        self.fail_once = None

    def request(self, path, method="GET", **data):
        route = path.split("?")[0]
        if method == "GET":
            pages = {
                "planning-statuses": [{"name": name, "category": category} for name, category in
                                      (("Backlog", "backlog"), ("Todo", "planned"), ("In progress", "started"),
                                       ("In review", "started"), ("Done", "completed"))],
                "milestones": list(self.milestones.values()), "issues": list(self.rows.values()),
                "labels": [{"name": k, "color": v} for k, v in im.COLORS.items()],
                "releases": [], "pulls": self.pulls,
            }
            if route in pages:
                return deepcopy(pages[route])
            return deepcopy(self.rows[int(route.split("/")[1])])
        self.writes.append((route, method, data))
        if self.fail_once == method:
            self.fail_once = None
            raise RuntimeError("simulated transport failure")
        if route == "milestones" and method == "POST":
            self.milestones[data["title"]] = dict(data, number=len(self.milestones) + 10, state="open")
            return deepcopy(self.milestones[data["title"]])
        parts = route.split("/")
        row = self.rows[int(parts[1])]
        if method == "PATCH" and len(parts) == 2:
            if "milestone" in data:
                row["milestone"] = next(m for m in self.milestones.values() if m["number"] == data["milestone"])
            if "status" in data:
                row["status"] = {"name": data["status"]}
                if data["status"] == "Done":
                    row.update(state="closed", state_reason="completed")
            return deepcopy(row)
        if method == "POST" and parts[2:] == ["labels"]:
            row["labels"].extend({"name": name} for name in data["labels"] if name not in im.labels(row))
            return deepcopy(row["labels"])
        if method == "DELETE" and parts[2] == "labels":
            row["labels"].remove({"name": unquote(parts[3])})
            return deepcopy(row["labels"])
        raise AssertionError((route, method, data))


def run_repo(api, **options):
    args = SimpleNamespace(**dict({"bootstrap": False, "accept": None, "activate": None, "board": False}, **options))
    with redirect_stdout(StringIO()):
        im.reconcile(api, POLICY, args)


class ReconciliationTest(unittest.TestCase):
    def test_dry_run_never_writes_even_when_work_is_pending(self):
        api = Repository([dict(issue(10, "Todo"), status=None, milestone=None)], apply=False)
        original = deepcopy(api.rows)
        run_repo(api, bootstrap=True)
        self.assertEqual(api.rows, original)
        api.rows[10] = issue(10, "In review")
        run_repo(api, accept=10)
        self.assertEqual(api.writes, [])
        with patch.object(im.subprocess, "run") as process:
            with self.assertRaises(RuntimeError):
                im.Api().request("issues/10", "PATCH", status="Done")
            process.assert_not_called()

    def test_migration_and_repetition_preserve_original_work(self):
        rows = [dict(issue(10, "Todo"), status=None, milestone=None), issue(12, stage="research"),
                issue(25, "In progress", stage="ongoing"), issue(117, "In review", "requires-approval"),
                issue(80, "Done", state_reason="duplicate"), issue(81, "Todo", pull_request={})]
        api = Repository(rows)
        run_repo(api, bootstrap=True)
        self.assertEqual(set(api.milestones), set(im.VERSIONS))
        self.assertEqual(im.native(api.rows[10]), "Todo")
        self.assertEqual(api.rows[10]["milestone"]["title"], "v0.6")
        self.assertIsNone(api.rows[12]["milestone"])
        self.assertIsNone(api.rows[25]["milestone"])
        self.assertFalse(any(path in ("issues/80", "issues/81") or "due_on" in data
                             for path, method, data in api.writes))
        api.writes.clear()
        run_repo(api, bootstrap=True)
        self.assertFalse(api.writes)

    def test_transport_failure_after_status_write_converges_on_rerun(self):
        api = Repository([issue(10, "Todo")])
        api.pulls = [PR]
        api.fail_once = "POST"
        with self.assertRaisesRegex(RuntimeError, "transport failure"):
            run_repo(api)
        self.assertEqual(im.native(api.rows[10]), "In progress")
        run_repo(api)
        self.assertEqual(im.labels(api.rows[10]), {"P1", "stage:0.6", "unrelated", "pool:active", "status:in-progress"})
        self.assertEqual(sum(method == "PATCH" for _, method, _ in api.writes), 1)
        api.writes.clear()
        run_repo(api)
        self.assertFalse(api.writes)

    def test_manual_accept_changes_only_selected_issue(self):
        unrelated = dict(issue(11, "Todo"), status={"name": "In progress"})
        api = Repository([issue(10, "In review"), unrelated])
        run_repo(api, accept=10)
        self.assertEqual(api.rows[11], unrelated)
        self.assertTrue(all(path.startswith("issues/10") for path, _, _ in api.writes))

    def test_manual_activate_does_not_use_unapplied_demotions(self):
        occupied = [issue(n, "Todo", "status:blocked") for n in range(200, 200 + im.LIMIT)]
        api = Repository([issue(10), *occupied])
        with self.assertRaisesRegex(ValueError, "Current active pool is full"):
            run_repo(api, activate=10)
        self.assertEqual(api.writes, [])

    def test_confirm_done_and_retry_without_reclosing(self):
        api = Repository([issue(10, "In review")])
        run_repo(api, accept=10)
        row = api.rows[10]
        self.assertEqual((row["state"], row["state_reason"], im.native(row)), ("closed", "completed", "Done"))
        self.assertEqual(im.labels(row) & im.MANAGED, {"status:done"})
        api.writes.clear()
        run_repo(api)
        self.assertEqual(api.writes, [])

    def test_failed_done_label_needs_lead_confirmation_before_cleanup(self):
        api = Repository([issue(10, "In review")])
        api.fail_once = "POST"
        with self.assertRaisesRegex(RuntimeError, "transport failure"):
            run_repo(api, accept=10)
        self.assertEqual(im.native(api.rows[10]), "Done")
        api.writes.clear()
        run_repo(api)
        self.assertFalse(api.writes)
        api.rows[10]["labels"].append({"name": "status:done"})
        api.rows[10]["milestone"] = None
        run_repo(api)
        self.assertEqual(im.labels(api.rows[10]) & im.MANAGED, {"status:done"})
        self.assertTrue(all(method == "DELETE" and "/labels/" in path for path, method, _ in api.writes))
        self.assertIsNone(api.rows[10]["milestone"])

    def test_missing_dependency_summary_fails_before_first_write(self):
        api = Repository([issue(10, "Todo"), issue(11, issue_dependencies_summary=None)])
        api.pulls = [PR]
        with self.assertRaises(RuntimeError):
            run_repo(api)
        self.assertFalse(api.writes)

    def test_blocked_column_stays_out_of_native_active(self):
        api = Repository([issue(10, "In progress", "status:blocked")])
        with patch("scripts.setup_development_board.sync_board") as sync:
            run_repo(api, board=True)
        self.assertEqual(sync.call_args.args[0][0]["status"], "Blocked")
        self.assertEqual(im.native(api.rows[10]), "Backlog")
        self.assertIn("status:blocked", im.labels(api.rows[10]))

    def test_reopened_dependency_stops_admission(self):
        api = Repository([issue(9), issue(8, "In progress")])
        with redirect_stdout(StringIO()), self.assertRaises(RuntimeError):
            im.update(api, issue(9), "Todo", MILESTONES, policy=POLICY)
        self.assertFalse(api.writes)

    def test_concurrent_close_aborts_before_mutation(self):
        api = Repository([issue(10, "Todo")])
        snapshot = deepcopy(api.rows[10])
        api.rows[10].update(state="closed", state_reason="duplicate")
        with redirect_stdout(StringIO()), self.assertRaises(RuntimeError):
            im.update(api, snapshot, "In progress", MILESTONES)
        self.assertFalse(api.writes)

    def test_unavailable_milestone_and_approval_fail_before_writing(self):
        api = Repository([issue(10, "Todo", "requires-approval")])
        with self.assertRaises(ValueError):
            run_repo(api, bootstrap=True)
        with self.assertRaises(ValueError):
            im.update(api, issue(10, milestone=None), "Backlog", {})
        with self.assertRaises(ValueError):
            im.update(api, issue(10, milestone=MILESTONES["v0.5"]), "Backlog", MILESTONES)
        self.assertFalse(api.writes)

    def test_pagination_across_pull_requests(self):
        api = im.Api()
        with patch.object(api, "request", side_effect=[[{"pull_request": {}}] * 100, [issue(10)]]) as get:
            self.assertEqual(list(im.read_issues(api)), [10])
            self.assertIn("page=2", get.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
