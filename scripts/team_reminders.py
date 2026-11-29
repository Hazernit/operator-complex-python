"""Scheduled reminders for open issues and weekly team reports."""
import datetime as dt
import json
import os
import re
import subprocess
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo("Europe/Moscow")
REPORT_ISSUE = 25
OWNER = "Hazernit"
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()


def due_date(body):
    match = re.search(r"(?im)^\*\*Дедлайн:\*\*\s*(\d{1,2})\s+([а-яё]+)\s+(\d{4})\s+года", body or "")
    if not match:
        match = re.search(r"(?im)^\*\*Дедлайн:\*\*\s*(\d{4}-\d{2}-\d{2})\b", body or "")
        if not match:
            return None
        try:
            return dt.date.fromisoformat(match[1])
        except ValueError:
            return None
    try:
        return dt.date(int(match[3]), MONTHS.index(match[2].lower()) + 1, int(match[1]))
    except ValueError:
        return None


def deadline_stage(due, today):
    days = (due - today).days
    return {3: "three", 1: "one", 0: "today"}.get(days, "overdue" if days < 0 else None)


def api(path, paginate=False):
    args = ["gh", "api", path]
    if paginate:
        args += ["--paginate", "--slurp"]
    value = json.loads(subprocess.check_output(args, text=True))
    return [item for page in value for item in page] if paginate else value


def mentions(users):
    return " ".join("@" + user for user in sorted(set(users), key=str.lower)
                    if re.fullmatch(r"[A-Za-z0-9-]{1,39}", user))


def post_once(repo, number, key, message, dry_run):
    marker = f"<!-- team-reminder:{key} -->"
    comments = api(f"repos/{repo}/issues/{number}/comments?per_page=100", True)
    if any(marker in (c.get("body") or "") and c.get("user", {}).get("login") == "github-actions[bot]" for c in comments):
        return
    if dry_run:
        print(f"Preview #{number}: {message}")
        return
    current = api(f"repos/{repo}/issues/{number}")
    if current["state"] != "open":
        return
    subprocess.run(["gh", "api", "--method", "POST", f"repos/{repo}/issues/{number}/comments",
                    "-f", f"body={message}\n\n{marker}", "--silent"], check=True)


def main():
    repo = os.environ["GH_REPO"]
    dry = os.environ.get("DRY_RUN", "true").lower() != "false"
    today = dt.datetime.now(MOSCOW).date()
    issues = api(f"repos/{repo}/issues?state=open&per_page=100", True)
    for issue in issues:
        if "pull_request" in issue or issue["number"] == REPORT_ISSUE:
            continue
        due = due_date(issue.get("body"))
        if not due:
            continue
        stage = deadline_stage(due, today)
        if not stage:
            continue
        users = [a["login"] for a in issue.get("assignees", [])]
        if stage == "overdue" or not users:
            users.append(OWNER)
        message = {"three": "До дедлайна осталось 3 дня.", "one": "До дедлайна остался 1 день.",
                   "today": "Сегодня дедлайн.", "overdue": "Срок выполнения задачи истёк."}[stage]
        post_once(repo, issue["number"], f"deadline:{due}:{stage}",
                  f"{mentions(users)}, {message} Срок: {due:%d.%m.%Y} (МСК). Просьба сообщить статус и возможные сложности.", dry)
    if today.weekday() not in (6, 0):
        return
    # Direct collaborators with write-level access, excluding owner and bots.
    collaborators = api(f"repos/{repo}/collaborators?affiliation=direct&per_page=100", True)
    users = [u["login"] for u in collaborators if u.get("type") == "User"
             and u["login"].lower() != OWNER.lower()
             and u.get("permissions", {}).get("push")]
    if not users:
        raise RuntimeError("No direct write collaborators returned; check token access")
    report = ("Подготовьте отчёт о работе за неделю перед Григорием: что сделано, результаты, сложности и план."
              if today.weekday() == 6 else
              "Отправьте готовый отчёт о работе за неделю Дмитрию в Telegram: [@mr_hayz](https://t.me/mr_hayz) — до встречи с Григорием.")
    post_once(repo, REPORT_ISSUE, f"weekly:{today}", f"{mentions(users)}, {report}", dry)


if __name__ == "__main__":
    main()
