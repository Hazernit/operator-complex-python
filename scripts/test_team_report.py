"""Offline checks for attribution, GitHub boundaries and the saved public Excel files."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import team_report as team
from report_members import MANIFEST, OWNER_ID, confirmed, members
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

    def test_full_name_replies_from_issue_113(self):
        cases = [
            (5, "Apillene", "Войтков Иван Юрьевич"),
            (6, "Ssonamy", "Сальников Лев Владимирович"),
            (8, "Wisysr", "Желобаев Кирилл Олегович"),
        ]
        replies = [comment(login, name) for _, login, name in cases]
        approvals = [approve(n, login) for n, login, _ in cases]
        self.assertEqual(confirmed(replies), {})
        self.assertEqual(confirmed(approvals), {})
        self.assertEqual(confirmed(approvals + replies), {
            n: login.lower() for n, login, _ in cases})
        roster = members(approvals + replies)
        for n, login, name in cases:
            self.assertEqual((roster[n - 1].name, roster[n - 1].login),
                             (name, login.lower()))
            self.assertEqual(members(replies)[n - 1].login, "")

    def test_full_name_requires_exact_match_and_valid_owner(self):
        name = "Сальников Лев Владимирович"
        reply, ok = comment("user", name), approve(6, "user")
        self.assertEqual(confirmed([comment("USER", "  " + name.upper() + "  "), ok]),
                         {6: "user"})
        for body in ["Сальников", "Сальников Лев", "Сальников Лев Иванович",
                     name + " @user", "ФИО: " + name, name.replace(" ", "\n", 1),
                     "Кривошеин Дмитрий Алексеевич", "Неизвестный Иван Иванович"]:
            with self.subTest(body=body):
                self.assertEqual(confirmed([comment("user", body), ok]), {})
        for claim in [comment("user", name, kind="Bot"),
                      comment("nefrvpene", name),
                      dict(reply, updated_at=WEEK.now.isoformat()),
                      comment("user", name, START)]:
            with self.subTest(claim=claim):
                self.assertEqual(confirmed([claim, approve(6, claim["user"]["login"])]), {})
        for approval in [approve(5, "user"), approve(6, "other"),
                         comment("Hazernit", ok["body"], START),
                         comment("other", ok["body"], START, OWNER_ID),
                         comment("Hazernit", ok["body"], START, OWNER_ID, "Bot")]:
            with self.subTest(approval=approval):
                self.assertEqual(confirmed([reply, approval]), {})

    def test_mixed_claim_formats_keep_conflict_protection(self):
        first = [comment("user", "Сальников Лев Владимирович"), approve(6, "user")]
        self.assertEqual(confirmed(first + [comment("user", "Участник 6")]), {6: "user"})
        self.assertEqual(confirmed(first + [comment("other", "Участник 6")]), {6: "user"})
        self.assertEqual(confirmed(first + [comment("other", "Участник 6"),
                                           approve(6, "other")]), {})
        self.assertEqual(confirmed(first + [comment("user", "Участник 5"),
                                           approve(5, "user")]), {})

    def test_full_name_uses_the_same_validated_manifest_as_report(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        old, new = "Сальников Лев Владимирович", "Сальников Лев Александрович"
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps(data, ensure_ascii=False).replace(old, new),
                                encoding="utf-8")
            ok = approve(6, "user")
            self.assertEqual(confirmed([comment("user", old), ok], manifest), {})
            self.assertEqual(confirmed([comment("user", new), ok], manifest), {6: "user"})
            roster = members([comment("user", new), ok], manifest)
            self.assertEqual((roster[5].name, roster[5].login), (new, "user"))
            data["leadership"]["members"].append({"name": new})
            manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                confirmed([comment("user", old), ok], manifest)
            with self.assertRaises(ValueError):
                members([comment("user", old), ok], manifest)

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

    def test_full_name_claim_controls_excel_attribution(self):
        reply = comment("Ssonamy", "Сальников Лев Владимирович")
        pr = dict(number=41, title="feat: обновить отчёты", user={"login": "Ssonamy"},
                  created_at=EARLY)
        done = pull_row(pr, "14.12 01:00")
        items = [issue(90, "Ssonamy")]
        for comments, expected in [([reply], False), ([reply, approve(6, "Ssonamy")], True)]:
            with self.subTest(approved=expected):
                with patch.object(team, "pages", side_effect=[comments, items]):
                    team.build(self.out, WEEK, [done], [])
                report, tasks = sheet(self.team), sheet(self.tasks)
                self.assertEqual(report["B11"], "Сальников Лев Владимирович")
                self.assertEqual(report["D11"], "Обновил отчёты." if expected else "")
                self.assertEqual("#90" in tasks["D11"], expected)
                self.assertEqual("не подтверждён" in report["H11"], not expected)
                self.assertEqual(report["D10"], "")
                self.assertEqual(report["D12"], "")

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
