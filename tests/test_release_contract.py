"""Unit tests for deterministic release names and discovery contract."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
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

    def test_dotnet_plan_uses_the_sdk_pinned_in_global_json(self):
        sdk = json.loads((release.ROOT / "global.json").read_text(encoding="utf-8"))["sdk"]["version"]
        version = release.runtime_version()
        info = release.plan(self.tag.replace("0.4.0", version))
        self.assertEqual(info["dotnet_sdk"], sdk)

    def test_launcher_manifest_uses_desktop_version_and_is_checked_after_extraction(self):
        platform = "Windows-x64"
        component = {"component": "launcher", "version": "0.1.0", "kind": "dotnet",
                     "project": "launcher/Launcher.csproj", "assembly": "Launcher", "targets": {platform: {}}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            template = root / "launcher" / "launcher.manifest.json"
            template.parent.mkdir()
            template.write_text('{"appName":"Example","version":"0.3.0"}', encoding="utf-8")
            out = root / "packages"

            def fake_run(command, **_):
                if command[:2] == ["dotnet", "publish"]:
                    folder = Path(command[command.index("-o") + 1])
                    folder.mkdir()
                    (folder / "Launcher.exe").touch()

            with (
                patch.object(release, "ROOT", root),
                patch.object(release, "native_platform", return_value=platform),
                patch.object(release.platform, "system", return_value="Windows"),
                patch.object(release, "plan", return_value={"version": "0.4.0", "components": [component]}),
                patch.object(release.shutil, "which", return_value="dotnet"),
                patch.object(release, "run", side_effect=fake_run) as run,
            ):
                release.build_extras(self.tag, platform, out)
                extracted = out / "_components" / "launcher-verified" / "launcher"
                self.assertEqual(json.loads((extracted / template.name).read_text(encoding="utf-8")),
                                 {"appName": "Example", "version": "0.4.0"})
                self.assertEqual(json.loads((extracted / "RELEASE_INFO.json").read_text(encoding="utf-8"))["version"], "0.1.0")
                self.assertEqual(json.loads(template.read_text(encoding="utf-8"))["version"], "0.3.0")
                self.assertEqual(run.call_args.args[0], [str(extracted / "Launcher.exe"), "--smoke-test"])

                archive_directory = release.archive_directory

                def archive_wrong_version(folder, destination):
                    (folder / template.name).write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
                    archive_directory(folder, destination)

                run.reset_mock()
                with patch.object(release, "archive_directory", side_effect=archive_wrong_version):
                    with self.assertRaisesRegex(ValueError, "extracted desktop version"):
                        release.build_extras(self.tag, platform, out)
                run.assert_called_once()

    def test_packager_rejects_dev_tag_with_a_different_project_version(self):
        version = release.runtime_version()
        wrong_version = "10.20.30" if version != "10.20.30" else "30.20.10"
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, str(release.ROOT / "scripts/package_desktop.py"),
                                     "--source", str(release.ROOT), "--out", tmp, "--edition", "new-interface",
                                     "--tag", self.tag.replace("0.4.0", wrong_version), "--source-sha", "a" * 40],
                                    capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("does not match pyproject.toml", result.stderr)

    def test_paths_reject_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "escapes"):
                release.checked_path("../outside", Path(tmp))

    def test_shell_strings_are_not_commands(self):
        with self.assertRaises(ValueError):
            release.commands(["go build"], "build")


if __name__ == "__main__":
    unittest.main()
