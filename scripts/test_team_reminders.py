import datetime as dt
import unittest
from unittest.mock import patch
import team_reminders as r


class RemindersTest(unittest.TestCase):
    def test_dates(self):
        due = dt.date(2026, 12, 6)
        self.assertEqual(r.due_date("**Дедлайн:** 6 декабря 2026 года, 23:59 МСК"), due)
        self.assertEqual(r.due_date("**Дедлайн:** 2026-12-06"), due)
        self.assertIsNone(r.due_date("**Дедлайн:** 2026-02-30"))
        self.assertIsNone(r.due_date("No deadline"))
        for days, expected in [(4, None), (3, "three"), (2, None), (1, "one"), (0, "today"), (-1, "overdue")]:
            self.assertEqual(r.deadline_stage(due, due - dt.timedelta(days=days)), expected)

    @patch("team_reminders.subprocess.run")
    @patch("team_reminders.api")
    def test_duplicate(self, api, run):
        api.return_value = [{"body": "<!-- team-reminder:key -->", "user": {"login": "github-actions[bot]"}}]
        r.post_once("owner/repo", 1, "key", "message", False)
        run.assert_not_called()

    @patch("team_reminders.subprocess.run")
    @patch("team_reminders.api")
    def test_closed(self, api, run):
        api.side_effect = [[], {"state": "closed"}]
        r.post_once("owner/repo", 1, "key", "message", False)
        run.assert_not_called()

    @patch("team_reminders.subprocess.run")
    @patch("team_reminders.api")
    def test_dry(self, api, run):
        api.return_value = []
        r.post_once("owner/repo", 1, "key", "message", True)
        run.assert_not_called()

    def test_mentions(self):
        self.assertEqual(r.mentions(["b", "a", "a", "invalid name"]), "@a @b")


if __name__ == "__main__":
    unittest.main()
