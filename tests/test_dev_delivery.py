"""Run the workflow's exact release guard with local, disposable input."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

from scripts import build_native_installer as native


WORKFLOW = (native.ROOT / ".github/workflows/desktop-dev.yml").read_text(encoding="utf-8")
PUBLISH = WORKFLOW.split("\n  publish:\n", 1)[1]
GUARD = textwrap.dedent(PUBLISH.split("python - <<'PY'\n", 1)[1].split("\n          PY\n", 1)[0])


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out, self.delivery = self.root / "release-files", self.root / "delivery"
        self.out.mkdir()
        self.delivery.mkdir()
        sha = "a" * 40
        tag = f"v{native.release.runtime_version()}-dev.20261220T030000Z.r1.a1.{sha[:12]}"
        self.portable = native.release.plan(tag)["assets"]
        self.names = [native.contract(tag, sha, t)["entry"].name for t in (native.WINDOWS, native.MAC)]
        self.names.append(f"OperatorComplex-{tag}-desktop-installer-Linux-x64.deb")
        for name in self.portable:
            (self.out / name).write_bytes(b"portable")
        for name in self.names:
            path = self.delivery / name
            path.write_bytes(b"installer")
            (self.delivery / (name + ".sha256")).write_bytes(native.digest(path).encode("ascii"))

    def guard(self):
        env = dict(os.environ, EXPECTED_ASSETS=json.dumps(self.portable),
                   EXPECTED_INSTALLERS=json.dumps(self.names))
        return subprocess.run([sys.executable, "-c", GUARD], cwd=self.root, env=env,
                              capture_output=True, text=True, timeout=30)

    def test_native_jobs_precede_publication_only_from_main(self):
        self.assertIn("needs: [prepare, build, native-installers, linux-deb]", PUBLISH)
        self.assertIn("if: github.event_name == 'workflow_run'", PUBLISH)
        self.assertNotIn("actions/checkout", PUBLISH)
        self.assertEqual(WORKFLOW.count("contents: write"), 1)
        self.assertNotIn("if: github.event_name == 'pull_request'\n",
                         WORKFLOW.split("  native-installers:\n", 1)[1])

    def test_exact_delivery_including_native_packages(self):
        result = self.guard()
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = (self.out / "SHA256SUMS.txt").read_text().splitlines()
        self.assertEqual(sorted(self.names + list(self.portable)), [line[66:] for line in lines])
        for line in lines:
            self.assertEqual(line[:64], hashlib.sha256((self.out / line[66:]).read_bytes()).hexdigest())

    def test_corruption_stops_before_promotion(self):
        (self.delivery / self.names[-1]).write_bytes(b"wrong")
        self.assertNotEqual(self.guard().returncode, 0)
        self.assertEqual({p.name for p in self.out.iterdir()}, set(self.portable))

    def test_missing_native_checksum(self):
        (self.delivery / (self.names[0] + ".sha256")).unlink()
        self.assertNotEqual(self.guard().returncode, 0)

    def test_no_unplanned_assets(self):
        (self.delivery / "unexpected.exe").write_bytes(b"other")
        self.assertNotEqual(self.guard().returncode, 0)

    def test_no_incomplete_component_set(self):
        next(self.out.iterdir()).unlink()
        self.assertNotEqual(self.guard().returncode, 0)
