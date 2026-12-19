"""Resolve the public project roster and explicit owner confirmations in issue #113."""
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re

MANIFEST = Path(__file__).resolve().parents[1] / "launcher" / "launcher.manifest.json"
CONFIRMATIONS = 113
OWNER_ID = 40500293
# Stable numbers in #113, independent of the order of the Launcher groups.
# Logins already documented in TEAM_ROADMAP, docs/presentations and issue #86.
ROSTER = {
    1: ("Кривошеин", "hazernit", "Team Lead / Architect / Backend / DevOps"),
    2: ("Верещагин", "daniil-ver-s", "Frontend Developer"),
    3: ("Кузьмин", "nefrvpene", "Backend / Robotics / QA"),
    4: ("Долбышев", "", "Backend Developer"),
    5: ("Войтков", "", "Robotics Simulation Engineer"),
    6: ("Сальников", "", "Robotics Simulation Engineer"),
    7: ("Теняков", "", "Robotics Simulation Engineer"),
    8: ("Желобаев", "", "Robotics Simulation Engineer"),
    9: ("Викулов", "", "Robotics Simulation Engineer"),
    10: ("Романовская", "ronastushaaa", "Project Manager"),
    11: ("Петряева", "anchkss", "Project Manager"),
}


@dataclass(frozen=True)
class Member:
    number: int
    name: str
    login: str
    role: str


def confirmed(comments, manifest=MANIFEST):
    """Match a numbered or exact manifest-name claim to a later owner reply."""
    return _confirmed(comments, _manifest_names(manifest))


def _confirmed(comments, names):
    fixed = {login for _, login, _ in ROSTER.values() if login}
    by_name = {names[n].lower(): n for n in range(4, 10)}
    claims, approvals = {}, {}
    for comment in comments:
        user = comment.get("user") or {}
        login = user.get("login", "").lower()
        if user.get("type") != "User" or not login:
            continue
        body = (comment.get("body") or "").strip().lower()
        claim = re.fullmatch(r"участник ([4-9])", body)
        approval = re.fullmatch(r"подтверждаю ([4-9]) @([a-z0-9-]{1,39})", body)
        number = int(claim[1]) if claim else by_name.get(body)
        if number is not None and login not in fixed:
            pair = number, login
            claims[pair] = min(claims.get(pair, comment["updated_at"]), comment["updated_at"])
        if approval and user.get("id") == OWNER_ID and login == "hazernit":
            pair = int(approval[1]), approval[2]
            approvals[pair] = max(approvals.get(pair, ""), comment["created_at"])
    numbers, logins = defaultdict(set), defaultdict(set)
    for (number, login), stamp in approvals.items():
        claim_time = claims.get((number, login))
        if claim_time and claim_time < stamp:
            numbers[number].add(login)
            logins[login].add(number)
    result = {}
    for number, choices in numbers.items():
        account = next(iter(choices))
        if len(choices) == 1 and len(logins[account]) == 1:
            result[number] = account
        else:
            print(f"::warning::Conflicting confirmed accounts for participant {number} in #{CONFIRMATIONS}")
    return result


def _manifest_names(manifest):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    names = defaultdict(set)
    for group in [data["leadership"], *data["groups"]]:
        for person in group.get("members", []):
            name = person["name"]
            names[name.split()[0]].add(name)
    if set(names) != {entry[0] for entry in ROSTER.values()} or any(len(v) != 1 for v in names.values()):
        raise ValueError("Check the updated Launcher roster before assigning report rows")
    return {n: next(iter(names[surname])) for n, (surname, _, _) in ROSTER.items()}


def members(comments, manifest=MANIFEST):
    names = _manifest_names(manifest)
    bindings = _confirmed(comments, names)
    return [Member(n, names[n], login or bindings.get(n, ""), role)
            for n, (_, login, role) in ROSTER.items()]
