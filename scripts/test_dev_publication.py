"""Exercise the Linux release workflow step with a disposable GitHub CLI stub."""

import os
from pathlib import Path
import subprocess
import textwrap


WORKFLOW = (Path(__file__).resolve().parents[1] / ".github/workflows/desktop-dev.yml").read_text(encoding="utf-8")
PUBLISH_COMMAND = textwrap.dedent(WORKFLOW.split("Publish unique development prerelease\n", 1)[1]
                                  .split("        run: |\n", 1)[1].split("\n      - name:", 1)[0])
SOURCE = "a" * 40


def publish(root, main_sha, *, existing=False, publish_fails=False):
    gh = root / "gh"
    gh.write_text(
        """#!/bin/sh
case "$1:$2" in
    release:view) test "$MOCK_EXISTING" = yes ;;
    api:*/git/ref/tags/*) exit 1 ;;
    api:*/git/ref/heads/main) printf '%s\\n' "$MOCK_MAIN_SHA" ;;
    release:create)
        printf '%s\\n' "$@" > release-command.txt
        test "$MOCK_PUBLISH_FAILS" = no ;;
    *) exit 99 ;;
esac
""", encoding="utf-8")
    gh.chmod(0o700)
    files = root / "release-files"
    files.mkdir()
    (files / "SHA256SUMS.txt").write_text("verified asset manifest\n", encoding="utf-8")
    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
               SOURCE_SHA=SOURCE, TAG=f"v0.5.0-dev.20261220T030000Z.r1.a1.{SOURCE[:12]}",
               GITHUB_REPOSITORY="example/repo", GITHUB_RUN_ID="11",
               TEST_RUN_URL="https://github.com/example/repo/actions/runs/10", MOCK_MAIN_SHA=main_sha,
               MOCK_EXISTING="yes" if existing else "no", MOCK_PUBLISH_FAILS="yes" if publish_fails else "no")
    result = subprocess.run(["bash", "-euo", "pipefail", "-c", PUBLISH_COMMAND], cwd=root, env=env,
                            capture_output=True, text=True, timeout=30)
    record = (root / "DEV-DELIVERY.txt").read_text(encoding="utf-8")
    assert (files / "SHA256SUMS.txt").read_text(encoding="utf-8") == "verified asset manifest\n"
    return result, record


def test_only_the_current_verified_commit_is_published(tmp_path):
    result, record = publish(tmp_path, SOURCE)
    assert result.returncode == 0, result.stderr
    arguments = (tmp_path / "release-command.txt").read_text(encoding="utf-8").splitlines()
    assert arguments[arguments.index("--target") + 1] == SOURCE
    assert "status=published\n" in record


def test_superseded_verified_commit_is_recorded_without_publishing(tmp_path):
    current = "b" * 40
    result, record = publish(tmp_path, current)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "release-command.txt").exists()
    assert "status=superseded\n" in record
    assert f"source={SOURCE}\nmain={current}\n" in record


def test_missing_current_sha_cannot_approve_publication(tmp_path):
    result, record = publish(tmp_path, "")
    assert result.returncode != 0
    assert not (tmp_path / "release-command.txt").exists()
    assert "main=unknown\n" in record


def test_existing_tag_or_release_is_not_overwritten(tmp_path):
    result, record = publish(tmp_path, SOURCE, existing=True)
    assert result.returncode != 0
    assert not (tmp_path / "release-command.txt").exists()
    assert "status=existing-tag-or-release\n" in record


def test_publish_api_failure_is_visible_in_the_record(tmp_path):
    result, record = publish(tmp_path, SOURCE, publish_fails=True)
    assert result.returncode != 0
    assert (tmp_path / "release-command.txt").exists()
    assert "status=publish-failed\n" in record
