"""Build a public weekly digest from GitHub metadata and the first-parent history of main."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = "Hazernit/operator-complex-python"
URL = f"https://github.com/{REPO}"
MSK = ZoneInfo("Europe/Moscow")
CHECKS = {"Python tests", "Linux source launcher", "Desktop dev releases", "Web Playwright"}
STATUS = {"success": "Успешно", "failure": "Ошибка", "cancelled": "Отменено",
          "timed_out": "Тайм-аут", "skipped": "Пропущено", "in_progress": "В работе",
          "queued": "В очереди", "waiting": "Ожидает запуска", "action_required": "Нужно действие"}


@dataclass(frozen=True)
class Week:
    now: dt.datetime

    @property
    def start(self):
        day = self.now.astimezone(MSK).date()
        return dt.datetime.combine(day - dt.timedelta(days=day.weekday()), dt.time.min, MSK)

    @property
    def title(self):
        return f"Отчёт за {self.start.isocalendar().week}-ю неделю"

    @property
    def dates(self):
        return f"{self.start:%d.%m.%Y} — {self.start + dt.timedelta(days=6):%d.%m.%Y}"

    def includes(self, value):
        return self.start <= dt.datetime.fromisoformat(value) <= self.now


@dataclass(frozen=True)
class Row:
    label: str
    title: str
    detail: str
    url: str
    author: str = ""
    created: str = ""


def pages(path, key=None):
    """Use page numbers so we can stop reading closed PRs before the reporting period."""
    page = 1
    while True:
        separator = "&" if "?" in path else "?"
        endpoint = f"repos/{REPO}/{path}{separator}per_page=100&page={page}"
        result = json.loads(subprocess.check_output(["gh", "api", endpoint], timeout=60))
        items = result[key] if key else result
        yield from items
        if len(items) < 100:
            return
        page += 1


def clean(text):
    # Titles are untrusted plain text. Do not copy PR bodies, e-mails or author profiles.
    return " ".join("".join(c for c in text if c.isprintable()).split())[:240]


def pull_row(pr, when):
    number = int(pr["number"])
    return Row(f"PR #{number}", clean(pr["title"]), when, f"{URL}/pull/{number}",
               (pr.get("user") or {}).get("login", "").lower(), pr.get("created_at", ""))


def changes(week):
    merged = {}
    for pr in pages("pulls?base=main&state=closed&sort=updated&direction=desc"):
        if dt.datetime.fromisoformat(pr["updated_at"]) < week.start:
            break
        if pr["merged_at"] and week.includes(pr["merged_at"]):
            merged[pr["merge_commit_sha"]] = pr

    # Only count integrations once, even when a branch contains many commits or merges.
    log = subprocess.check_output([
        "git", "log", "HEAD", "--first-parent", "--format=%H%x09%cI%x09%s",
        "--since-as-filter=" + week.start.isoformat(), "--until=" + week.now.isoformat(),
    ], text=True)
    accepted = []
    for line in log.splitlines():
        sha, stamp, title = line.split("\t", 2)
        if not week.includes(stamp):
            continue
        local = dt.datetime.fromisoformat(stamp).astimezone(MSK).strftime("%d.%m  %H:%M")
        if sha in merged:
            accepted.append(pull_row(merged[sha], local))
        else:
            accepted.append(Row(sha[:7], clean(title) or "Коммит", local, f"{URL}/commit/{sha}"))
    pending = [pull_row(p, "Черновик" if p["draft"] else "Открыт")
               for p in pages("pulls?base=main&state=open&sort=updated&direction=desc")]
    return accepted, pending


def checks(week):
    since = week.start.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    latest = {}
    for run in pages(f"actions/runs?branch=main&created=%3E%3D{since}", "workflow_runs"):
        name = run["name"]
        if (name not in CHECKS or run["event"] not in ("push", "workflow_run")
                or not week.includes(run["created_at"])):
            continue
        if name not in latest or run["id"] > latest[name]["id"]:
            latest[name] = run
    rows = []
    for name, run in sorted(latest.items()):
        status = run["conclusion"] or run["status"]
        rows.append(Row(run["head_sha"][:7], name, STATUS.get(status, status),
                        f"{URL}/actions/runs/{int(run['id'])}"))
    return rows


def escape(text):
    # Numeric entities render as text in a GFM table, even for pipes, links or HTML.
    return re.sub(r"[^\w .,:/()\-–—]", lambda m: f"&#{ord(m[0])};", text)


def render(out, week, accepted, pending, runs, *, excel=False):
    from weekly_report_pdf import write_pdf

    out.mkdir(parents=True, exist_ok=True)
    stamp = week.now.astimezone(MSK).strftime("%d.%m.%Y в %H:%M МСК")
    parts = [
        ("Принято в main", accepted, "С понедельника изменений в основной ветке ещё нет."),
        ("Проверки и сборки", runs, "На этой неделе запусков для main пока нет."),
        ("Открытые PR", pending, "Открытых PR в main нет."),
    ]
    text = [f"# {week.title}", "", "**Проект 4 · Единый операторский комплекс**  ",
            f"{week.dates} · Обновлено {stamp}", "",
            f"[Скачать PDF]({URL}/raw/refs/heads/weekly-reports/report.pdf?download=1)", ""]
    if excel:
        base = f"{URL}/raw/refs/heads/weekly-reports"
        text.extend([f"[Отчёт команды (Excel)]({base}/team.xlsx?download=1) · "
                     f"[Распределение задач (Excel)]({base}/tasks.xlsx?download=1)", ""])
    for title, rows, empty in parts:
        text.extend([f"## {title} · {len(rows)}", ""])
        if rows:
            text.extend(["| Ссылка | Изменение или проверка | Время (МСК) или статус |",
                         "| --- | --- | --- |"])
            for row in rows:
                text.append(f"| [{row.label}]({row.url}) | {escape(row.title)} | {row.detail} |")
        else:
            text.append(empty)
        text.append("")
    text.append("Для каждой проверки показан последний запуск за неделю и его коммит. "
                "Открытые PR показаны на момент формирования отчёта.")
    (out / "README.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    (out / "week.svg").write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" width="344" height="46" viewBox="0 0 344 46">
  <title>{week.title} · {week.dates}</title>
  <rect width="344" height="46" rx="6" fill="#e9f2ff"/>
  <g text-anchor="middle" font-family="DejaVu Sans,Arial,sans-serif" fill="#12396b">
    <text x="172" y="19" font-size="16" font-weight="bold">{week.title}</text>
    <text x="172" y="37" font-size="14">{week.dates}</text>
  </g>
</svg>
""", encoding="utf-8")
    write_pdf(out / "report.pdf", week, stamp, parts)


if __name__ == "__main__":
    from team_report import build

    current = Week(dt.datetime.now(MSK))
    folder = Path("output/weekly")
    accepted, pending = changes(current)
    render(folder, current, accepted, pending, checks(current), excel=True)
    build(folder, current, accepted, pending)
