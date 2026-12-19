"""Offline tests, including a real temporary Git origin with no GitHub credentials."""
import contextlib
import datetime as dt
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import publish_docs as pub
import readme_gallery as gallery
import weekly_report as report
from report_members import members
from team_report import forms

ROOT = Path(__file__).resolve().parents[1]
MONDAY = report.Week(dt.datetime.fromisoformat("2026-12-13T21:00:00+00:00"))


class Reports(unittest.TestCase):
    def test_midnight_and_iso_year(self):
        self.assertEqual(MONDAY.dates, "14.12.2026 — 20.12.2026")
        self.assertTrue(MONDAY.includes("2026-12-14T00:00:00+03:00"))
        self.assertFalse(MONDAY.includes("2026-12-13T20:59:59Z"))
        self.assertFalse(MONDAY.includes("2026-12-14T00:00:01+03:00"))
        sunday = report.Week(dt.datetime.fromisoformat("2027-01-03T20:59:59Z"))
        self.assertEqual(sunday.title, "Отчёт за 53-ю неделю")
        self.assertEqual(sunday.dates, "28.12.2026 — 03.01.2027")
        self.assertEqual(report.Week(sunday.now + dt.timedelta(seconds=1)).title, "Отчёт за 1-ю неделю")

    def test_merged_direct_open_and_cutoff(self):
        closed = [{"number": 2, "title": "Изменение", "updated_at": "2026-12-13T21:00:00Z",
                   "merged_at": "2026-12-13T21:00:00Z", "merge_commit_sha": "abc"},
                  {"updated_at": "2026-12-10T00:00:00Z"}]
        opened = [{"number": 3, "draft": True, "title": "Проверка"}]
        history = "abc\t2026-12-14T00:00:00+03:00\tmerge\nfed\t2026-12-13T21:00:00Z\tdirect"
        with patch.object(report, "pages", side_effect=[closed, opened]), \
                patch.object(subprocess, "check_output", return_value=history):
            accepted, pending = report.changes(MONDAY)
        self.assertEqual([row.label for row in accepted], ["PR #2", "fed"])
        self.assertEqual(pending[0].detail, "Черновик")

    def test_latest_run_excludes_pr_and_older_week(self):
        run = dict(id=33, event="push", name="Python tests", status="completed", conclusion="success",
                   created_at="2026-12-13T21:00:00Z", head_sha="12345678")
        runs = [run, dict(run, id=35, conclusion=None, status="in_progress"),
                dict(run, id=37, event="pull_request"), dict(run, id=45, created_at="2026-12-13T20:59:59Z")]
        with patch.object(report, "pages", return_value=runs):
            result = report.checks(MONDAY)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].detail, "В работе")
        self.assertTrue(result[0].url.endswith("/35"))

    def test_markdown_and_pagination(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            report.render(out, MONDAY, [], [], [])
            self.assertIn("ещё нет", (out / "README.md").read_text())
            self.assertIn(MONDAY.dates, (out / "week.svg").read_text())
            ElementTree.parse(out / "week.svg")
            row = report.Row("PR #1", "a|b <img> ![](http://test) " + "Я" * 170, "Открыт", report.URL)
            report.render(out, MONDAY, [row] * 60, [], [])
            md = (out / "README.md").read_text()
            self.assertNotIn("<img>", md)
            self.assertNotIn("a|b", md)
            self.assertNotIn("![](", md)
            self.assertGreater((out / "report.pdf").read_bytes().count(b"/Type /Page"), 2)


class Gallery(unittest.TestCase):
    def test_preserves_every_byte_outside_markers(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            before, after = "До\r\n", "\nПосле\r\n"
            md = Path("README.md")
            md.write_bytes((before + gallery.START + "old" + gallery.END + after).encode())
            for source in gallery.SOURCES.values():
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b"\x89PNG\r\n\x1a\n" + source.name.encode())
            gallery.update()
            first = md.read_bytes()
            self.assertTrue(first.startswith((before + gallery.START).encode()))
            self.assertTrue(first.endswith((gallery.END + after).encode()))
            gallery.update()
            self.assertEqual(first, md.read_bytes())
            with gallery.SOURCES["web"].open("ab") as stream:
                stream.write(b"new")
            gallery.update()
            self.assertNotEqual(first, md.read_bytes())
            for name in gallery.SOURCES:
                self.assertIn(f"docs/readme-gallery/{name}.png", md.read_text())

    def test_markers_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            for bad in ("", gallery.END + gallery.START, gallery.START * 2 + gallery.END):
                Path("README.md").write_text(bad)
                with self.assertRaises(ValueError):
                    gallery.update()
                self.assertEqual(Path("README.md").read_text(), bad)

    def test_project_readme_assets(self):
        md = (ROOT / "README.md").read_text()
        self.assertIn(gallery.gallery(), md)
        for name in gallery.SOURCES:
            self.assertTrue((ROOT / gallery.DEST / (name + ".png")).is_file())
        for part in ("weekly-reports/week.svg", "tree/weekly-reports", "weekly-reports/report.pdf",
                     "weekly-reports/team.xlsx", "weekly-reports/tasks.xlsx"):
            self.assertIn(part, md)


class LocalBranches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(contextlib.chdir(tmp.name))
        # Never inherit an Actions checkout, a git hook or a real push URL.
        self.enterContext(patch.dict(os.environ, {
            "GIT_CONFIG_COUNT": "0", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
        }))
        pub.git("init", "--bare", "-q", "remote.git")
        Path("source").mkdir()
        self.enterContext(contextlib.chdir("source"))
        pub.git("init", "-q", "-b", "main")
        pub.git("config", "user.name", "Test")
        pub.git("config", "user.email", "test@example.invalid")
        pub.git("remote", "add", "origin", "../remote.git")
        self.commit("First\r\n", "a")

    def commit(self, content, image):
        Path("README.md").write_bytes(content.encode())
        folder = Path("docs/screenshots")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "test.png").write_text(image)
        pub.git("add", ".")
        pub.git("commit", "-qm", "snapshot")

    def test_previous_versions_survive_merge_backfill_and_retry(self):
        pub.git("switch", "-qc", "preview")
        script = Path(pub.WORKFLOW)
        script.parent.mkdir(parents=True)
        script.write_text("test")
        Path("frontend/web").mkdir(parents=True)
        Path("frontend/web/README.md").write_text("web")
        self.commit("Second", "b")
        pub.git("switch", "-q", "main")
        pub.git("merge", "--no-ff", "-qm", "accept", "preview")
        self.assertFalse(pub.remote("old"))
        pub.archive()
        self.assertEqual(subprocess.check_output(["git", "show", "origin/old:0001/README.md"]), b"First\r\n")
        self.assertEqual(pub.git("show", "origin/old:0001/docs/screenshots/test.png"), "a")
        self.commit("Third", "c")
        self.commit("Fourth", "d")
        pub.archive()
        old = pub.remote("old")
        self.assertEqual(pub.git("show", "origin/old:0002/README.md"), "Second")
        self.assertEqual(pub.git("show", "origin/old:0003/README.md"), "Third")
        self.assertEqual(pub.git("show", "origin/old:0002/frontend/web/README.md"), "web")
        self.assertEqual(pub.git("show", "HEAD:README.md"), "Fourth")
        pub.archive()
        self.assertEqual(pub.remote("old"), old)
        self.assertFalse(pub.git("status", "--short"))

    def test_report_assets_only_and_no_main_push(self):
        out = Path("output/weekly")
        report.render(out, MONDAY, [], [], [], excel=True)
        forms(out, MONDAY, members([]), {}, [], [])
        for file in ("team.xlsx", "tasks.xlsx"):
            self.assertIn(f"weekly-reports/{file}?download=1", (out / "README.md").read_text())
        pub.report()
        tip = pub.remote("weekly-reports")
        self.assertEqual(pub.git("ls-tree", "--name-only", tip).splitlines(),
                         ["README.md", "report.pdf", "tasks.xlsx", "team.xlsx", "week.svg"])
        pub.report()
        self.assertEqual(pub.remote("weekly-reports"), tip)
        self.assertFalse(pub.git("ls-remote", "--heads", "origin", "main"))
        with self.assertRaises(ValueError):
            pub.publish("main", "unused", "test")


if __name__ == "__main__":
    unittest.main()
