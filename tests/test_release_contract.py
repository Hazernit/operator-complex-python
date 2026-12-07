"""Unit tests for deterministic release names and discovery contract."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("release_preflight", Path(__file__).resolve().parents[1] / "scripts/release_preflight.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseContractTest(unittest.TestCase):
    tag = "v0.4.0-dev.20261207T143700Z.r12.a1.2e01c55a199e"

    def test_asset_names(self):
        self.assertEqual(release.filename(self.tag, "new-interface", "Linux-x64"), f"OperatorComplex-{self.tag}-new-interface-Linux-x64.tar.gz")
        self.assertEqual(release.filename(self.tag, "installer", "Windows-x64", "0.5.0", "exe"), f"OperatorComplex-{self.tag}-installer-v0.5.0-Windows-x64.exe")

    def test_plan_includes_runtime_and_component_versions(self):
        extras = [{"component": "launcher", "version": "0.5.0", "kind": "dotnet",
                   "sdk": "8.0.x", "targets": {"Windows-x64": {}}}]
        with patch.object(release, "discover", return_value=("0.4.0", extras, [])):
            info = release.plan(self.tag)
            self.assertEqual(len(info["assets"]), 4)
            self.assertIn(release.filename(self.tag, "launcher", "Windows-x64", "0.5.0"), info["assets"])
            self.assertEqual(info["dotnet_sdk"], "8.0.x")
            with self.assertRaisesRegex(ValueError, "Tag does not match"):
                release.plan(self.tag.replace("0.4.0", "0.5.0"))

    def test_paths_reject_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "escapes"):
                release.checked_path("../outside", Path(tmp))

    def test_shell_strings_are_not_commands(self):
        with self.assertRaises(ValueError):
            release.commands(["go build"], "build")


if __name__ == "__main__":
    unittest.main()
