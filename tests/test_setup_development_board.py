"""Offline regression tests for GitHub Projects provisioning."""
import unittest
from unittest.mock import Mock, patch

from scripts import setup_development_board as board


def page(nodes, cursor=None):
    return {"nodes": nodes, "totalCount": len(nodes),
            "pageInfo": {"hasNextPage": bool(cursor), "endCursor": cursor}}


def fields():
    names = ("Title", "Assignees", "Milestone", *board.OPTIONS)
    result = {name: {"name": name, "id": f"field-{i}", "databaseId": i}
              for i, name in enumerate(names, 1)}
    for name in board.OPTIONS:
        options = [dict(opt, id="opt-" + opt["name"]) for opt in board.desired_options(name, [])]
        result[name].update(dataType="SINGLE_SELECT", options=options)
    return result


ROW = {"number": 86, "node_id": "issue", "status": "Backlog", "priority": "P0", "target": "v0.5"}
ITEM = {"id": "item", "isArchived": False, "content": {"id": "issue"},
        "status": {"name": "Backlog"}, "priority": {"name": "P0"}, "target": {"name": "v0.5"}}
DATA = {"user": {"id": "owner", "login": "Hazernit"}, "viewer": {"id": "owner"}, "repository": {"id": "repo"}}
LIVE = {"repository": {"issue": {"id": "issue", "state": "OPEN", "status": {"name": "Backlog"}}}}


def metadata():
    return {"url": "https://github.com/users/Hazernit/projects/123", "id": "board", "number": 123,
            "user_id": "Hazernit", "workflows": page([]), "fields": page(list(fields().values())),
            "repositories": page([{"id": "repo"}]), "views": page([]), "closed": False, "viewerCanUpdate": True}


class SetupTest(unittest.TestCase):
    def test_setup_preview_no_writes(self):
        with patch.object(board, "GitHub") as client:
            api = client.return_value
            api.gql.side_effect = [DATA, {"user": {"projectsV2": page([])}}]
            self.assertEqual(board.sync_board([ROW], setup=True), "")
            api.post.assert_not_called()
            api.mutate.assert_not_called()

    def test_creation_links_repo_and_returns_canonical_url(self):
        api = Mock()
        api.gql.side_effect = [DATA, {"user": {"projectsV2": page([])}}, {"node": metadata()}]
        api.mutate.return_value = {"projectV2": {"id": "board"}}
        result = board.find_board(api, setup=True, apply=True)
        self.assertEqual(result["url"], metadata()["url"])
        api.mutate.assert_called_once_with("createProjectV2", "projectV2{id}", title=board.TITLE,
                                           repositoryId="repo", ownerId="owner")

    def test_paginated_discovery_prevents_duplicate_creation(self):
        api = Mock()
        projects = [{"title": board.TITLE, "id": "board"}]
        api.gql.side_effect = [DATA, {"user": {"projectsV2": page([], "next")}},
                               {"user": {"projectsV2": page(projects)}}, {"node": metadata()}]
        board.find_board(api, setup=True, apply=True)
        api.mutate.assert_not_called()

    def test_existing_option_ids_preserved_and_colors_idempotent(self):
        old = [{"id": "existing", "name": "In Progress", "color": "RED", "description": "Notes"},
               {"id": "custom", "name": "Waiting", "color": "GRAY", "description": ""}]
        result = board.desired_options("Status", old)
        self.assertEqual([o["name"] for o in result[:6]], list(board.OPTIONS["Status"]))
        self.assertEqual(result[2], dict(old[0], name="In progress", color="YELLOW"))
        self.assertEqual(result[-1], old[-1])
        self.assertEqual(result, board.desired_options("Status", result))

    def test_six_views_with_grouping_then_no_duplicate_on_rerun(self):
        api = Mock()
        api.post.return_value = {"value": {"html_url": "https://example.test/1"}}
        project = metadata()
        schema = fields()
        board.ensure_views(api, project, schema, apply=True)
        payloads = {call.args[1]["name"]: call.args[1] for call in api.post.call_args_list}
        self.assertEqual(len(payloads), 6)
        self.assertEqual(api.post.call_args.args[0], "users/Hazernit/projectsV2/123/views")
        self.assertEqual(payloads["Full Board"]["vertical_group_by"], [schema["Status"]["databaseId"]])
        self.assertEqual(payloads["By Assignee"]["group_by"], [schema["Assignees"]["databaseId"]])
        self.assertEqual(payloads["Roadmap"]["group_by"], [schema["Target Version"]["databaseId"]])
        self.assertNotIn("visible_fields", payloads["Roadmap"])
        self.assertIn("pool:active", payloads["Active Sprint"]["filter"])
        self.assertIn("stage:research", payloads["Research"]["filter"])
        self.assertIn("In review", payloads["QA & Review"]["filter"])
        for n, (name, (layout, query, group)) in enumerate(board.VIEWS.items(), 1):
            view = dict(name=name, layout=layout.upper() + "_LAYOUT", number=n, filter=query)
            view["verticalGroupByFields" if layout == "board" else "groupByFields"] = page([{"name": group}])
            project["views"]["nodes"].append(view)
        api.reset_mock()
        board.ensure_views(api, project, schema, apply=True)
        api.mutate.assert_not_called()
        api.post.assert_not_called()

    def test_runtime_cannot_create_project_or_change_fields(self):
        api = Mock()
        api.gql.side_effect = [DATA, {"user": {"projectsV2": page([])}}]
        with self.assertRaises(RuntimeError):
            board.find_board(api, apply=True, setup=False)
        partial = metadata()
        partial["fields"]["nodes"].pop()
        with self.assertRaises(RuntimeError):
            board.ensure_fields(api, partial, apply=True, setup=False)
        api.mutate.assert_not_called()

    def test_create_field_name_is_not_the_mutation_name(self):
        with patch.dict("os.environ", {"PROJECT_TOKEN": "test"}):
            api = board.GitHub()
            api.post = Mock(return_value={"data": {"op": {"projectV2Field": fields()["Priority"]}}})
            api.mutate("createProjectV2Field", "projectV2Field{__typename}", name="Priority",
                       dataType="SINGLE_SELECT", projectId="board", singleSelectOptions=[])
            payload = api.post.call_args.args[1]
            self.assertIn("CreateProjectV2FieldInput!", payload["query"])
            self.assertEqual(payload["variables"]["input"]["name"], "Priority")
            self.assertTrue(api.post.call_args.kwargs["write"])

    def test_graphql_partial_errors_are_fatal(self):
        with patch.dict("os.environ", {"PROJECT_TOKEN": "test"}):
            api = board.GitHub()
            api.post = Mock(return_value={"errors": [{"message": "forbidden"}], "data": {}})
            with self.assertRaisesRegex(RuntimeError, "forbidden"):
                api.gql("query{viewer{id}}")


class CardsTest(unittest.TestCase):
    def test_add_existing_issue_and_verify_then_noop(self):
        api = Mock()
        empty = {"node": {"items": page([])}}
        existing = {"node": {"items": page([ITEM])}}
        api.gql.side_effect = [empty, LIVE, LIVE, LIVE, existing, existing]
        api.mutate.return_value = {"item": {"id": "item"}}
        board.sync_cards(api, metadata(), fields(), [ROW], apply=True)
        names = [entry.args[0] for entry in api.mutate.call_args_list]
        self.assertEqual(names, ["addProjectV2ItemById"] + 3 * ["updateProjectV2ItemFieldValue"])
        api.mutate.reset_mock()
        board.sync_cards(api, metadata(), fields(), [ROW], apply=True)
        api.mutate.assert_not_called()

    def test_dry_run_existing_board_never_writes(self):
        api = Mock()
        api.gql.return_value = {"node": {"items": page([])}}
        board.sync_cards(api, metadata(), fields(), [ROW], apply=False)
        api.mutate.assert_not_called()

    def test_failed_write_verification_is_reported(self):
        api = Mock()
        api.gql.return_value = {"node": {"items": page([ITEM])}}
        with self.assertRaisesRegex(RuntimeError, "verification failed"):
            board.sync_cards(api, metadata(), fields(), [dict(ROW, priority="P2")], apply=True)
        api.mutate.assert_called_once()

    def test_archive_and_historical_issues_untouched(self):
        api = Mock()
        api.gql.return_value = {"node": {"items": page([dict(ITEM, isArchived=True)])}}
        rows = [dict(ROW, status="Todo"), dict(ROW, node_id="other", number=87, status="Done")]
        board.sync_cards(api, metadata(), fields(), rows, apply=True)
        api.mutate.assert_not_called()

    def test_drift_between_reads_prevents_close_or_reopen(self):
        for state, desired in (("CLOSED", "Backlog"), ("OPEN", "Done")):
            with self.subTest(state=state):
                api = Mock()
                item = dict(ITEM, status={"name": "In progress"})
                api.gql.side_effect = [{"node": {"items": page([item])}},
                                       {"repository": {"issue": {"id": "issue", "state": state}}}]
                with self.assertRaisesRegex(RuntimeError, "state or identity"):
                    board.sync_cards(api, metadata(), fields(), [dict(ROW, status=desired)], apply=True)
                api.mutate.assert_not_called()

    def test_no_done_for_duplicate_or_open_issue(self):
        for state, reason in (("closed", "not_planned"), ("closed", "duplicate"), ("open", None)):
            with self.assertRaises(RuntimeError):
                board.sync_board([dict(ROW, state=state, state_reason=reason, status="Done")], apply=True)

    def test_duplicate_inputs_rejected_before_connection(self):
        with self.assertRaisesRegex(RuntimeError, "Ambiguous"):
            board.sync_board([ROW, ROW], apply=True)

    def test_blocked_requires_backlog(self):
        api = Mock()
        api.gql.return_value = LIVE
        board.check_status(api, dict(ROW, status="Blocked"))
        with self.assertRaisesRegex(RuntimeError, "native status"):
            board.check_status(api, dict(ROW, status="Todo"))

    def test_revision_requires_native_status_and_valid_priority(self):
        api = Mock()
        issue = {"number": 86, "id": "issue", "status": {"name": "Backlog"}, "milestone": None,
                 "labels": page([{"name": "P0"}, {"name": "stage:research"}])}
        api.gql.return_value = {"repository": {"issues": page([issue])}}
        self.assertEqual(list(board.open_rows(api)), [dict(ROW, target="Research")])
        issue["status"] = None
        with self.assertRaisesRegex(RuntimeError, "native status"):
            list(board.open_rows(api))


if __name__ == "__main__":
    unittest.main()
