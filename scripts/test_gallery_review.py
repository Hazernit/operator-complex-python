"""Exercise review content, resolution checks and GitHub retries without network access."""
import hashlib
import struct
import unittest
from pathlib import Path
from unittest.mock import patch

import gallery_review as review


def sample_pr():
    return {"number": 123, "user": {"login": review.BOT}, "base": {"ref": "main", "sha": "a" * 40},
            "head": {"repo": {"full_name": review.REPO}, "sha": "b" * 40, "ref": "docs/readme-gallery-12-1"}}


def sample_issue(state="open"):
    return {"body": review.marker(123), "state": state, "user": {"login": review.BOT},
            "assignees": [{"login": review.REVIEWER}], "html_url": "https://example.invalid/issues/42"}


class VisualReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).resolve().parents[1] / review.DEST
        cls.new = {name: (f"https://example.invalid/{name}.png", (folder / f"{name}.png").read_bytes())
                   for name in review.SCREENS}

    def test_readme_digest_and_launcher_match_committed_images(self):
        root = Path(__file__).resolve().parents[1]
        readme = (root / "README.md").read_text(encoding="utf-8")
        block = readme.split("<!-- readme-gallery:start -->")[1].split("<!-- readme-gallery:end -->")[0]
        digest = hashlib.sha256()
        for name in review.SOURCES:
            self.assertIn(f"docs/readme-gallery/{name}.png", block)
            digest.update(self.new[name][1])
        self.assertIn(f"<!-- sha256: {digest.hexdigest()} -->", block)
        self.assertEqual(self.new["launcher"][1], (root / review.SOURCES["launcher"]).read_bytes())

    def test_real_gallery_and_bad_dimensions(self):
        self.assertEqual(review.SCREENS.keys(), review.SOURCES.keys())
        for name, (_, data) in self.new.items():
            w, h = review.dimensions(name, data)
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)
            with self.assertRaises(ValueError):
                review.dimensions(name, data[:16] + struct.pack(">II", w - 1, h) + data[24:])
            with self.assertRaises(ValueError):
                review.dimensions(name, data[:20])
        web = self.new["web"][1]
        with self.assertRaises(ValueError):
            review.dimensions("web", web[:20] + struct.pack(">I", 899) + web[24:])

    def test_changed_new_and_unchanged(self):
        old = self.new.copy()
        del old["history"]
        old["settings"] = ("https://example.invalid/old.png", old["settings"][1] + b"old")
        with patch.object(review, "snapshots", side_effect=[old, self.new]):
            task = review.brief(123, "a" * 40, "b" * 40)
        body = task["body"]
        self.assertEqual(task["assignees"], ["Daniil-Ver-S"])
        self.assertIn("@Daniil-Ver-S", body)
        self.assertIn(review.marker(123), body)
        self.assertIn("390×844", body)
        self.assertIn("https://example.invalid/old.png", body)
        self.assertEqual(body.count("В прежнем README"), 1)
        self.assertEqual(body.split("<details>")[0].count("<img "), 3)
        self.assertEqual(body.count("<img "), 9)
        self.assertEqual(body.count("- [ ]"), 8)
        self.assertNotIn("Closes #", body)

    def test_caption_only(self):
        with patch.object(review, "snapshots", return_value=self.new):
            result = review.brief(9, "a" * 40, "b" * 40)["body"]
        self.assertIn("Сами PNG не изменились", result)
        self.assertEqual(result.count("<img "), 8)
        self.assertIn("https://example.invalid/settings.png", result)

    def test_no_unrelated_or_fork_pr(self):
        human, fork, other = sample_pr(), sample_pr(), sample_pr()
        human["user"]["login"] = "contributor"
        fork["head"]["repo"]["full_name"] = "other/project"
        other["head"]["ref"] = "feature/docs"
        with patch.object(review, "api", return_value=[human, fork, other]) as api:
            review.assign()
        self.assertEqual(api.call_count, 1)

    def test_one_task_on_retry_even_if_closed(self):
        for state in ("open", "closed"):
            with patch.object(review, "api", side_effect=[[sample_pr()], [sample_issue(state)]]) as api:
                review.assign()
            self.assertEqual(api.call_count, 2)

    def test_new_task_and_missing_assignee(self):
        for missing in (False, True):
            created = sample_issue()
            if missing:
                created["assignees"] = []
            with patch.object(review, "api", side_effect=[[sample_pr()], [], created]) as api, \
                    patch.object(review, "snapshots", side_effect=[{}, self.new]):
                if missing:
                    with self.assertRaises(RuntimeError):
                        review.assign()
                else:
                    review.assign()
            self.assertEqual(api.call_count, 3)
            path, payload = api.call_args.args
            self.assertEqual(path, "issues")
            self.assertEqual(payload["assignees"], [review.REVIEWER])
            self.assertIn("PR #123", payload["title"])
            self.assertIn(review.marker(123), payload["body"])


if __name__ == "__main__":
    unittest.main()
