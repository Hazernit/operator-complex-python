"""Build the two compact weekly forms from the same GitHub snapshot as the PDF."""
from dataclasses import replace

from report_members import CONFIRMATIONS, members
from report_text import link_text, result, short, subject, task_text
from report_xlsx import Cell, workbook
from weekly_report import URL, pages

# These are team topics from the project roadmap and the supplied weekly form.
# They are never presented as personal assignments or completed work.
TOPICS = {
    "Backend Developer": (2, 44),
    "Robotics Simulation Engineer": (24, 30, 49),
    "Project Manager": (86,),
}
LINK_LIMIT = 42  # rows 5–46 in the source workbook


def assignments(member, issues):
    assigned = [i for i in issues.values() if member.login and
                any(a["login"].lower() == member.login for a in i["assignees"])]
    assigned.sort(key=lambda i: (i["updated_at"], i["number"]), reverse=True)
    tasks = [(issue, len(issue["assignees"]) > 1) for issue in assigned[:3]]
    for n in TOPICS.get(member.role, ()):
        if n in issues and issues[n] not in assigned and len(tasks) < 3:
            tasks.append((issues[n], True))
    return tasks


def direct_authors(week, accepted):
    # The committer of a merge is often the reviewer, not the PR author.
    direct = {r.url.rsplit("/", 1)[1] for r in accepted if "/commit/" in r.url}
    if not direct:
        return accepted
    authors = {}
    since = week.start.isoformat().replace("+", "%2B")
    for item in pages(f"commits?sha=main&since={since}"):
        if item["sha"] in direct and len(item["parents"]) <= 1:
            authors[item["sha"]] = (item.get("author") or {}).get("login", "").lower()
    return [replace(row, author=authors.get(row.url.rsplit("/", 1)[1], row.author))
            for row in accepted]


def three(items):
    return (items + ["", "", ""])[:3]


def highlights(member, accepted, pending):
    groups = {}
    for change in accepted + pending:
        topic, text = result(change, member.number in (10, 11), change in pending)
        if topic not in groups and len(groups) < 3:
            groups[topic] = ([change], text)
        elif topic in groups:
            refs, current = groups[topic]
            if text not in current and len(current + " " + text) <= 110:
                groups[topic] = (refs + [change], current + " " + text)
    return list(groups.values())


def evidence(member, accepted, pending, tasks):
    rows = []
    for row in accepted + pending:
        status = row.detail if row in pending else "Принято в main"
        title = short(f"{row.label} — {subject(row.title)}", 64)
        rows.append([member.name, title, status, Cell(row.url, row.url)])
    for issue, shared in tasks:
        link = f"{URL}/issues/{issue['number']}"
        owner = member.role if shared else member.name
        rows.append([owner, task_text(issue, False),
                     "Задача направления" if shared else "Назначено в GitHub", Cell(link, link)])
    return rows


def forms(out, week, roster, issues, accepted, pending):
    tasks, report, checks, links = [], [], [], []
    period = f"Московский Политех   /   Проект 4   /   Неделя {week.start.isocalendar().week}   /   {week.dates}"
    pairing = f"{URL}/issues/{CONFIRMATIONS}"
    for person in roster:
        identification = [person.number, person.name, person.role]
        work = assignments(person, issues)
        cells = [Cell(task_text(issue, shared), f"{URL}/issues/{issue['number']}", "D8" if shared else "")
                 for issue, shared in work]
        tasks.append(identification + three(cells))

        done = [r for r in accepted if person.login and r.author == person.login]
        opened = [r for r in pending if person.login and r.author == person.login
                  and r.created and week.includes(r.created)]
        chosen = highlights(person, done, opened)
        sources = evidence(person, done, opened, work)
        links.append(sources)
        ids = [r.label for group, _ in chosen for r in group] + [f"#{i['number']}" for i, _ in work]
        refs = [Cell(link_text(group[0]), group[0].url) for group, _ in chosen]
        refs.extend(Cell(f"Задача #{i['number']}", f"{URL}/issues/{i['number']}") for i, _ in work)
        if not person.login:
            status = Cell("Аккаунт пока не подтверждён", style_from="H9")
            refs.insert(0, Cell(f"Подтвердить аккаунт в #{CONFIRMATIONS}", pairing))
            detail = "После подтверждения можно сверить личный вклад."
        elif done or opened:
            states = []
            if done:
                states.append(f"Принято в main — {len(done)}")
            if opened:
                states.append(f"Открыто PR за неделю — {len(opened)}")
            status = Cell(". ".join(states), style_from="H8" if done else "H9")
            detail = "Принятые изменения учтены по автору." if done else "Работа ожидает приёмки."
        else:
            status = Cell("Новых PR и изменений в main за неделю нет")
            detail = "Открытые задачи указаны для справки."
        report.append(identification + three([text for _, text in chosen])
                      + [short(", ".join(ids), 70), status] + three(refs))
        source = refs[0].url if refs else ""
        checks.append([person.name.split()[0], status.value, Cell(source, source), detail])

    # Give each participant space before listing extra references from a busy week.
    unique = {}
    for index in range(max(map(len, links), default=0)):
        for group in links:
            if index < len(group):
                row = group[index]
                unique.setdefault((row[0], row[-1].url), row)
        if len(unique) >= LINK_LIMIT:
            break
    sources = list(unique.values())[:LINK_LIMIT]
    sources.sort(key=lambda row: row[0])
    note = "Задачи показывают область работы. В результатах учтены принятые изменения и отдельно отмечены новые открытые PR."
    footer = ("Фиолетовым выделены задачи направления и совместные назначения. "
              "Нажмите на задачу, чтобы открыть её в GitHub и увидеть исполнителей.")
    workbook(out / "tasks.xlsx", [
        (6, tasks, {"A2": period, "A3": "До трёх открытых задач на человека. Первыми идут недавно обновлённые личные назначения."}, footer),
    ])
    workbook(out / "team.xlsx", [
        (6, report, {"A2": period, "A3": note}, ""),
        (4, checks, {}, ""),
        (5, sources, {"A2": "До 42 ссылок на изменения и открытые задачи. Общие задачи могут относиться к нескольким участникам."}, ""),
    ])


def build(out, week, accepted, pending):
    roster = members(pages(f"issues/{CONFIRMATIONS}/comments"))
    issues = {i["number"]: i for i in pages("issues?state=open&sort=updated&direction=desc")
              if "pull_request" not in i and i["number"] != CONFIRMATIONS}
    forms(out, week, roster, issues, direct_authors(week, accepted), pending)
