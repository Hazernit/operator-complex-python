"""Manage the user-owned Development Board. No writes without --apply.

Use PROJECT_TOKEN or GH_TOKEN with project access, or sign in with gh.
Only manage this repository's issue cards. Do not close or reopen issues.
"""
import argparse
import json
import os
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

TITLE = "Operator Complex — Development Board"
REPO = 'repository(owner:"Hazernit",name:"operator-complex-python")'
PAGE = "pageInfo {hasNextPage endCursor}"
OPTIONS = {
    "Status": {"Backlog": "GRAY", "Todo": "BLUE", "In progress": "YELLOW",
               "In review": "PURPLE", "Blocked": "RED", "Done": "GREEN"},
    "Priority": {"P0": "RED", "P1": "ORANGE", "P2": "YELLOW", "P3": "GRAY"},
    "Target Version": {"v0.5": "BLUE", "v0.6": "GREEN", "v0.7": "YELLOW",
                       "v0.8": "ORANGE", "v0.9": "PURPLE", "v1.0": "PINK",
                       "Research": "GRAY", "Ongoing": "GRAY"},
}
KEYS = {"Status": "status", "Priority": "priority", "Target Version": "target"}
VIEWS = {
    "Active Sprint": ("board", 'is:open label:"pool:active"', "Status"),
    "Full Board": ("board", "", "Status"),
    "Roadmap": ("roadmap", "has:milestone", "Target Version"),
    "By Assignee": ("table", "is:open", "Assignees"),
    "QA & Review": ("table", 'is:open status:"In review"', None),
    "Research": ("table", 'label:"stage:research"', None),
}
FIELD = """... on ProjectV2FieldCommon {id name databaseId dataType}
    ... on ProjectV2SingleSelectField {options {id name color description}}"""
METADATA = """query($id:ID!){node(id:$id){... on ProjectV2 {
    number url viewerCanUpdate closed
    repositories(first:100){totalCount nodes{id}}
    fields(first:100){totalCount nodes{""" + FIELD + """}}
    workflows(first:100){totalCount nodes{name enabled}}
    views(first:100){totalCount nodes{id number name layout filter
        groupByFields(first:1){nodes{... on ProjectV2FieldCommon{name}}}
        verticalGroupByFields(first:1){nodes{... on ProjectV2FieldCommon{name}}}
    }}
}}}"""


class GitHub:
    def __init__(self):
        self.token = os.getenv("PROJECT_TOKEN") or os.getenv("GH_TOKEN")
        if not self.token:
            try:
                self.token = subprocess.check_output(
                    ["gh", "auth", "token", "--hostname", "github.com"], text=True, timeout=15
                ).strip()
            except (OSError, subprocess.SubprocessError) as exc:
                raise RuntimeError("Set PROJECT_TOKEN or authenticate gh with project scope") from exc
        self.last_write = 0.0

    def post(self, path, payload, *, write=True):
        if write:
            # One request at a time. Never replay a mutation on an ambiguous failure.
            time.sleep(max(0, self.last_write + 1 - time.monotonic()))
            self.last_write = time.monotonic()
        request = Request("https://api.github.com/" + path, json.dumps(payload).encode(),
                          {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json",
                           "User-Agent": "operator-complex-board", "Accept": "application/vnd.github+json",
                           "X-GitHub-Api-Version": "2026-03-10"})
        try:
            with urlopen(request, timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            raise RuntimeError(f"GitHub {path}: HTTP {exc.code}, request {exc.headers.get('X-GitHub-Request-Id')}") from exc
        except (URLError, OSError, ValueError) as exc:
            raise RuntimeError(f"GitHub {path}: {type(exc).__name__}. Check state before retrying.") from exc

    def gql(self, query, **variables):
        result = self.post("graphql", {"query": query, "variables": variables},
                           write=query.lstrip().startswith("mutation"))
        if result.get("errors"):
            raise RuntimeError("GraphQL: " + "; ".join(e["message"] for e in result["errors"]))
        return result["data"]

    def mutate(self, operation, selection, **values):
        # Only internal operation names and fragments, never interpolated issue data.
        kind = operation[0].upper() + operation[1:] + "Input"
        query = "mutation($input:" + kind + "!){op:" + operation + "(input:$input){" + selection + "}}"
        result = self.gql(query, input=values)["op"]
        if result is None:
            raise RuntimeError(f"No payload for {operation}")
        return result


def pages(get_page):
    cursor = None
    while True:
        page = get_page(cursor)
        yield from page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return
        cursor = page["pageInfo"]["endCursor"]


def unique(nodes, key="name"):
    result = {}
    for node in nodes:
        value = node[key]
        if value in result:
            raise RuntimeError(f"Ambiguous {key} {value!r}. Resolve duplicate in GitHub.")
        result[value] = node
    return result


def find_board(api, *, apply, setup):
    data = api.gql("{viewer{id} user(login:\"Hazernit\"){id login} " + REPO + "{id}}")
    owner, repo_id = data["user"], data["repository"]["id"]
    query = """query($after:String){user(login:"Hazernit"){
        projectsV2(first:100,after:$after){nodes{id title} """ + PAGE + "}}}"
    projects = pages(lambda after: api.gql(query, after=after)["user"]["projectsV2"])
    found = [p for p in projects if p["title"].strip().casefold() == TITLE.casefold()]
    if len(found) > 1:
        raise RuntimeError("Ambiguous Development Board title")
    if found:
        project_id = found[0]["id"]
    else:
        if not setup or data["viewer"]["id"] != owner["id"]:
            raise RuntimeError("No visible board. Run setup as Hazernit with project access.")
        print("Create and link", TITLE)
        if not apply:
            return None
        project_id = api.mutate("createProjectV2", "projectV2{id}", title=TITLE, ownerId=owner["id"],
                                repositoryId=repo_id)["projectV2"]["id"]

    board = api.gql(METADATA, id=project_id)["node"]
    if board["closed"] or (apply and not board["viewerCanUpdate"]):
        raise RuntimeError("Board closed or not writable")
    for key in ("fields", "views", "repositories", "workflows"):
        if board[key]["totalCount"] != len(board[key]["nodes"]):
            raise RuntimeError(f"Refusing partial {key} inventory")
    if repo_id not in {r["id"] for r in board["repositories"]["nodes"]}:
        if not setup:
            raise RuntimeError("Development Board is not linked to the repository")
        print("Link repository")
        if apply:
            api.mutate("linkProjectV2ToRepository", "repository{id}", projectId=project_id, repositoryId=repo_id)
    board.update(id=project_id, user_id=owner["login"])
    print(board["url"])
    return board


def desired_options(name, options):
    """Preserve existing option IDs, descriptions and extra options used by the team."""
    existing = unique([dict(item, key=item["name"].casefold()) for item in options], "key")
    result = []
    for label, color in OPTIONS[name].items():
        old = existing.pop(label.casefold(), {})
        item = {"name": label, "color": color, "description": old.get("description", "")}
        if "id" in old:
            item["id"] = old["id"]
        result.append(item)
    return result + [o for o in options if o["name"].casefold() in existing]


def ensure_fields(api, board, *, setup, apply):
    fields = unique(board["fields"]["nodes"])
    for required in ("Status", "Assignees", "Milestone", "Title"):
        if required not in fields:
            raise RuntimeError(f"Missing built-in field {required}")
    for name in OPTIONS:
        field = fields.get(name)
        if field and field["dataType"] != "SINGLE_SELECT":
            raise RuntimeError(f"Expected single-select field {name}")
        old = field["options"] if field else []
        proposed = desired_options(name, old)
        if proposed == old:
            continue
        if not setup:
            if not set(OPTIONS[name]).issubset(o["name"] for o in old):
                raise RuntimeError(f"Run board setup first. Missing options for {name}")
            continue
        print("Configure field", name)
        if not apply:
            continue
        selection = "projectV2Field{" + FIELD + "}"
        if field:
            result = api.mutate("updateProjectV2Field", selection, fieldId=field["id"], singleSelectOptions=proposed)
        else:
            result = api.mutate("createProjectV2Field", selection, projectId=board["id"], dataType="SINGLE_SELECT",
                                name=name, singleSelectOptions=proposed)
        fields[name] = result["projectV2Field"]
    return fields


def ensure_views(api, board, fields, *, apply):
    views = unique(board["views"]["nodes"])
    for name, (layout, query, group) in VIEWS.items():
        view = views.get(name)
        if view:
            if view["layout"] != layout.upper() + "_LAYOUT" or (view["filter"] or "") != query:
                print("Update view", name)
                if apply:
                    api.mutate("updateProjectV2View", "projectV2View{id}", viewId=view["id"],
                               layout=layout.upper() + "_LAYOUT", filter=query)
            if group:
                key = "verticalGroupByFields" if layout == "board" else "groupByFields"
                if not any(n["name"] == group for n in (view[key] or {}).get("nodes", [])):
                    print(f"MANUAL: {name} → {'Column field' if layout == 'board' else 'Group by'} → {group} → Save")
            print(name, f"{board['url']}/views/{view['number']}")
            continue
        print("Create view", name)
        if not apply:
            continue
        payload = {"name": name, "layout": layout}
        if query:
            payload["filter"] = query
        if group:
            key = "vertical_group_by" if layout == "board" else "group_by"
            payload[key] = [fields[group]["databaseId"]]
        if layout != "roadmap":
            visible = ["Assignees", "Priority", "Milestone", "Target Version"]
            if layout == "table":
                visible = ["Title", "Status"] + visible
            payload["visible_fields"] = [fields[f]["databaseId"] for f in visible]
        created = api.post(f"users/{board['user_id']}/projectsV2/{board['number']}/views", payload)
        print(name, created.get("value", created)["html_url"])
    for workflow in board["workflows"]["nodes"]:
        print("Workflow", workflow["name"], "ON" if workflow["enabled"] else "OFF")


def inventory(api, project_id):
    values = " ".join(f'{key}:fieldValueByName(name:"{name}")' +
                      '{... on ProjectV2ItemFieldSingleSelectValue{name}}' for name, key in KEYS.items())
    query = """query($id:ID!,$after:String){node(id:$id){... on ProjectV2{
        items(first:100,after:$after,archivedStates:[ARCHIVED,NOT_ARCHIVED]){
            nodes{id isArchived content{... on Issue{id}} """ + values + "} " + PAGE + "}}}}"
    items = pages(lambda after: api.gql(query, id=project_id, after=after)["node"]["items"])
    return unique([dict(item, node_id=item["content"]["id"]) for item in items
                   if (item.get("content") or {}).get("id")], "node_id")


def check_status(api, row):
    """Recheck immediately before a move that could close or reopen the issue."""
    query = "query($n:Int!){" + REPO + "{issue(number:$n){id state stateReason status{name}}}}"
    issue = api.gql(query, n=row["number"])["repository"]["issue"]
    done = row["status"] == "Done"
    if not issue or issue["id"] != row["node_id"] or issue["state"] != ("CLOSED" if done else "OPEN"):
        raise RuntimeError(f"#{row['number']} state or identity changed")
    native = (issue["status"] or {}).get("name")
    expected = "Backlog" if row["status"] == "Blocked" else row["status"]
    if (done and issue["stateReason"] != "COMPLETED") or native != expected:
        raise RuntimeError(f"#{row['number']} changed or missing native status. Reconcile Issues first.")


def changes(row, item):
    return {f: row[k] for f, k in KEYS.items() if row.get(k) and row[k] != (item.get(k) or {}).get("name")}


def sync_cards(api, board, fields, rows, *, apply):
    items = inventory(api, board["id"])
    synced = []
    for row in rows:
        number, node_id = row["number"], row["node_id"]
        item = items.get(node_id)
        if item and item["isArchived"]:
            print(f"MANUAL: #{number} is archived. Skipping.")
            continue
        if not item and row["status"] == "Done":
            continue
        updates = changes(row, item or {})
        if not updates and item:
            continue
        print(f"#{number}", "update" if item else "add", updates)
        if not apply:
            continue
        if not item:
            check_status(api, row)
            item = api.mutate("addProjectV2ItemById", "item{id}",
                              projectId=board["id"], contentId=node_id)["item"]
        for name, label in updates.items():
            field = fields[name]
            option = unique(field["options"])[label]
            if name == "Status":
                check_status(api, row)
            api.mutate("updateProjectV2ItemFieldValue", "projectV2Item{id}", projectId=board["id"],
                       itemId=item["id"], fieldId=field["id"], value={"singleSelectOptionId": option["id"]})
        if "Status" in updates:
            check_status(api, row)
        synced.append(row)
    if synced:
        after = inventory(api, board["id"])
        for row in synced:
            if changes(row, after.get(row["node_id"], {})):
                raise RuntimeError(f"Board verification failed for #{row['number']}")


def sync_board(rows: list[dict], *, apply: bool = False, setup: bool = False) -> str:
    """Reconcile existing Issue rows. Only an explicit setup run may change board structure."""
    unique(rows, "number")
    unique(rows, "node_id")
    for row in rows:
        done = row["status"] == "Done"
        if row.get("state", "open") != ("closed" if done else "open") or (
                done and row.get("state_reason") != "completed"):
            raise RuntimeError(f"#{row['number']} inconsistent state")
        for field, key in KEYS.items():
            if (key == "status" or row.get(key) is not None) and row[key] not in OPTIONS[field]:
                raise RuntimeError(f"#{row['number']} unknown {field}")
    print("APPLY" if apply else "DRY-RUN", f"{len(rows)} issues")
    api = GitHub()
    board = find_board(api, apply=apply, setup=setup)
    if not board:
        print("Fields", list(OPTIONS), "Views", list(VIEWS))
        return ""
    fields = ensure_fields(api, board, setup=setup, apply=apply)
    if setup:
        ensure_views(api, board, fields, apply=apply)
    if rows:
        sync_cards(api, board, fields, rows, apply=apply)
    return board["url"]


def open_rows(api):
    query = "query($after:String){" + REPO + """{issues(states:[OPEN],first:100,after:$after){
        nodes{id number status{name} milestone{title} labels(first:100){totalCount nodes{name}}}
        """ + PAGE + "}}}"
    issues = pages(lambda after: api.gql(query, after=after)["repository"]["issues"])
    for issue in issues:
        if not issue["status"]:
            raise RuntimeError(f"#{issue['number']} has no native status. Reconcile Issues before import.")
        labels = {n["name"] for n in issue["labels"]["nodes"]}
        priorities = labels.intersection(OPTIONS["Priority"])
        if len(priorities) > 1 or len(labels) != issue["labels"]["totalCount"]:
            raise RuntimeError(f"#{issue['number']} ambiguous or truncated labels")
        target = (issue["milestone"] or {}).get("title")
        if "stage:research" in labels:
            target = "Research"
        elif "stage:ongoing" in labels:
            target = "Ongoing"
        status = issue["status"]["name"]
        if "status:blocked" in labels and status == "Backlog":
            status = "Blocked"
        yield dict(number=issue["number"], node_id=issue["id"], status=status,
                   priority=next(iter(priorities), None), target=target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Write changes to GitHub")
    mode.add_argument("--dry-run", action="store_true", help="Show changes only (default)")
    parser.add_argument("--setup-only", action="store_true", help="Skip importing open issues")
    args = parser.parse_args()
    try:
        sync_board([] if args.setup_only else list(open_rows(GitHub())), apply=args.apply, setup=True)
    except RuntimeError as error:
        parser.exit(1, f"ERROR: {error}\n")
