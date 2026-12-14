"""Offline checks for attribution, GitHub boundaries and the saved public Excel files."""
import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import team_report as team
from report_members import OWNER_ID, confirmed, members
from report_text import task_text
from report_xlsx import X
from weekly_report import URL, Row, Week, pull_row

WEEK = Week(dt.datetime.fromisoformat("2026-12-14T05:30:00Z"))
START = "2026-12-13T21:00:00Z"
EARLY = "2026-12-13T20:59:59Z"


def comment(login, text, when=EARLY, uid=12, kind="User"):
    return {"body": text, "user": {"login": login, "id": uid, "type": kind},
            "created_at": when, "updated_at": when}


def approve(number, login):
    return comment("Hazernit", f"Подтверждаю {number} @{login}", START, OWNER_ID)


def issue(number, *logins):
    return {"number": number, "assignees": [{"login": name} for name in logins],
            "updated_at": START, "title": "[v0.5][T01] Проверить отображение записей"}


def sheet(path, number=1):
    with ZipFile(path) as book:
        root = ET.fromstring(book.read(f"xl/worksheets/sheet{number}.xml"))
        assert root.find(f".//{X}f") is None
        return {c.get("r"): "".join(c.itertext()) for c in root.iter(X + "c")}


class AccountLinks(unittest.TestCase):
    def test_self_and_owner_required_in_any_api_order(self):
        reply, ok = comment("Student", "Участник 4"), approve(4, "STUDENT")
        self.assertEqual(confirmed([reply]), {})
        self.assertEqual(confirmed([ok]), {})
        self.assertEqual(confirmed([ok, reply]), {4: "student"})
        self.assertEqual(confirmed([reply, comment("Hazernit", ok["body"], START)]), {})
        self.assertEqual(confirmed([reply, comment("other", ok["body"], START, OWNER_ID)]), {})
        self.assertEqual(confirmed([dict(reply, updated_at=WEEK.now.isoformat()), ok]), {})
        self.assertEqual(confirmed([reply, approve(4, "elsewhere")]), {})

    def test_wrong_format_fixed_bot_or_conflicting_pair(self):
        ok = approve(4, "user")
        for claim in [comment("user", "Участник 4\n@someone"),
                      comment("user", "Участник 4", kind="Bot")]:
            self.assertEqual(confirmed([claim, ok]), {})
        self.assertEqual(confirmed([comment("nefrvpene", "Участник 4"), approve(4, "nefrvpene")]), {})
        first = [comment("user", "Участник 4"), ok]
        self.assertEqual(confirmed(first + [comment("user", "Участник 5"), approve(5, "user")]), {})
        self.assertEqual(confirmed(first + [comment("other", "Участник 4"), approve(4, "other")]), {})
        self.assertEqual(confirmed(first + [comment("other", "Участник 4")]), {4: "user"})

    def test_manifest_has_unique_full_names(self):
        roster = members([comment("user", "Участник 9"), approve(9, "user")])
        self.assertEqual(len(set(m.name for m in roster)), 11)
        self.assertTrue(roster[8].name.startswith("Викулов "))
        self.assertEqual(roster[8].login, "user")
        self.assertEqual(roster[0].login, "hazernit")


class WeeklyExcel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.team = self.out / "team.xlsx"
        self.tasks = self.out / "tasks.xlsx"

    def test_no_activity_no_claim_of_completion(self):
        team.forms(self.out, WEEK, members([]), {24: issue(24, "someone")}, [], [])
        report, tasks = sheet(self.team), sheet(self.tasks)
        self.assertIn(WEEK.dates, tasks["A2"])
        self.assertEqual(report["A2"], tasks["A2"])
        for n in range(6, 17):
            self.assertEqual(report[f"B{n}"], tasks[f"B{n}"])
            self.assertEqual(report[f"D{n}"], "")
        self.assertIn("Общая #24", tasks["D10"])
        self.assertIn("не подтверждён", report["H10"])
        self.assertEqual(len([v for v in sheet(self.team, 3).values() if v.endswith("/issues/24")]), 1)
        self.assertEqual(tasks["D6"], "")

    def test_github_snapshot_claim_author_open_cutoff_and_draft(self):
        comments = [comment("User", "Участник 4"), approve(4, "user")]
        items = [issue(90, "User"), issue(113, "User"), dict(issue(91, "User"), pull_request={})]
        pr = dict(number=41, title="feat: обновить отчёты", user={"login": "User"},
                  merged_by={"login": "Hazernit"}, created_at=EARLY)
        done = pull_row(pr, "14.12 01:00")
        draft = pull_row(dict(pr, number=42, created_at=START), "Черновик")
        stale = pull_row(dict(pr, number=43), "Открыт")
        with patch.object(team, "pages", side_effect=[comments, items]):
            team.build(self.out, WEEK, [done], [draft, stale])
        report, tasks = sheet(self.team), sheet(self.tasks)
        self.assertEqual(report["D6"], "")
        self.assertEqual(report["D9"], "Обновил отчёты.")
        self.assertIn("черновик PR #42", report["E9"])
        self.assertNotIn("#43", report["G9"])
        self.assertIn("#90", tasks["D9"])
        self.assertEqual(tasks["E9"], "")
        self.assertNotIn("Подтверждаю", str(report))
        self.assertIn("Черновик", sheet(self.team, 3).values())

    def test_direct_commits_exclude_unmatched_merges(self):
        rows = [Row(s, "Изменения", "", f"{URL}/commit/{s * 40}") for s in "abc"]
        commits = [dict(sha=s * 40, parents=[{}] * n, author={"login": "User"})
                   for s, n in zip("ab", [1, 2])]
        with patch.object(team, "pages", return_value=commits):
            self.assertEqual([r.author for r in team.direct_authors(WEEK, rows)], ["user", "", ""])

    def test_caps_safe_hyperlinks_and_repeatability(self):
        title = '=HYPERLINK("https://example.invalid","⚠") & <tag> ' + "Я" * 250
        items = {n: dict(issue(n, "Hazernit"), title=title) for n in range(10, 22)}
        rows = [Row(f"PR #{i}", title, "Принято", f"{URL}/pull/{i}", "hazernit") for i in range(70)]
        team.forms(self.out, WEEK, members([]), items, rows, [])
        before = self.team.read_bytes(), self.tasks.read_bytes()
        team.forms(self.out, WEEK, members([]), items, rows, [])
        self.assertEqual(before, (self.team.read_bytes(), self.tasks.read_bytes()))
        self.assertLessEqual(len(task_text(items[10], True)), 63)
        for file, limit in ((self.tasks, 63), (self.team, 110)):
            grid = sheet(file)
            for column in "DEF":
                self.assertLessEqual(len(grid[column+"6"]), limit)
            with ZipFile(file) as book:
                self.assertIsNone(book.testzip())
                for part in book.namelist():
                    if part.endswith(".rels"):
                        for rel in ET.fromstring(book.read(part)):
                            if rel.get("TargetMode") == "External":
                                self.assertTrue(rel.get("Target").startswith(URL + "/"))
        self.assertIn("D46", sheet(self.team, 3))
        self.assertNotIn("D47", sheet(self.team, 3))
        self.assertNotIn("G6", sheet(self.tasks))


if __name__ == "__main__":
    unittest.main()
