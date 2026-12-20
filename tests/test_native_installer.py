"""Contract checks use disposable metadata fixtures. Native install checks run in desktop-dev."""

import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from scripts import build_native_installer as native


class NativeInstallerTest(unittest.TestCase):
    def setUp(self):
        self.version = native.release.runtime_version()
        self.sha = "abc123" * 6 + "def0"
        self.tag = f"v{self.version}-dev.20261220T030000Z.r1.a1.{self.sha[:12]}"
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_release_names_and_publication_are_separate(self):
        for target, suffix in ((native.WINDOWS, "-Windows-x64-Setup.exe"), (native.MAC, "-macOS-arm64.dmg")):
            info = native.contract(self.tag, self.sha, target)
            name = info["entry"].name
            self.assertTrue(name.startswith(f"OperatorComplex-{self.tag}-installer-v"))
            self.assertTrue(name.endswith(suffix))
            self.assertEqual(info["entry"].parent, native.ROOT / "native-installers")
            self.assertNotIn(name, native.release.plan(self.tag)["assets"])

    def test_wrong_sha_or_native_target_rejected(self):
        for sha, target in (("0" * 40, native.WINDOWS), (self.sha[:12], native.MAC), (self.sha, "Linux-x64")):
            with self.subTest(sha=sha, target=target), self.assertRaises(ValueError):
                native.contract(self.tag, sha, target)

    def test_bad_output_path_is_not_accepted(self):
        data = native.read_json(native.CONTRACT)
        data["targets"][native.MAC]["entry"] = "../bad.dmg"
        with patch.object(native, "read_json", return_value=data), self.assertRaisesRegex(ValueError, "filename"):
            native.contract(self.tag, self.sha, native.MAC)

    def fixture(self, target):
        info = native.contract(self.tag, self.sha, target)
        windows = target == native.WINDOWS
        desktop = self.root / (native.DESKTOP if windows else native.DESKTOP + ".app")
        launcher = self.root / "launcher"
        launcher.mkdir()
        resources = desktop / "_internal" if windows else desktop / "Contents/Resources"
        for path in (resources / "config/demo_platforms.json", resources / "frontend/web/dist/index.html",
                     launcher / ("coreclr.dll" if windows else "libcoreclr.dylib")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.metadata = (desktop if windows else resources) / "RELEASE_INFO.json"
        self.metadata.write_text(json.dumps({
            "edition": "new-interface", "version": self.version, "release_tag": self.tag,
            "source_commit": self.sha, "built_on": "Windows" if windows else "Darwin",
            "architecture": "amd64" if windows else "arm64",
        }))
        (launcher / "RELEASE_INFO.json").write_text(json.dumps({
            "component": "launcher", "version": info["launcher_version"], "tag": self.tag, "target": target,
        }))
        (launcher / "launcher.manifest.json").write_text(json.dumps({"version": self.version}))
        entries = ((desktop / (native.DESKTOP + ".exe"), launcher / (native.HOST + ".exe")) if windows else
                   (desktop / "Contents/MacOS" / native.DESKTOP, launcher / native.HOST))
        for path in entries:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0\x64\x86")
            path.chmod(0o755)
        return desktop, launcher, info

    def test_windows_amd64_and_resources(self):
        pair = self.fixture(native.WINDOWS)
        desktop, launcher = native.verify_pair(*pair)
        self.assertEqual(launcher.name, native.HOST + ".exe")
        desktop.write_bytes(desktop.read_bytes()[:-2] + b"\x64\xaa")
        with self.assertRaisesRegex(ValueError, "x64 PE"):
            native.verify_pair(*pair)

    def test_checks_macos_binaries_with_native_lipo(self):
        pair = self.fixture(native.MAC)
        with patch.object(native, "run") as run:
            entries = native.verify_pair(*pair)
            self.assertEqual(run.call_count, 2)
            for path in entries:
                run.assert_any_call("lipo", path, "-verify_arch", "arm64")

    def test_full_source_sha_must_match_even_if_prefix_is_correct(self):
        pair = self.fixture(native.WINDOWS)
        data = native.read_json(self.metadata)
        data["source_commit"] = self.sha[:12] + "0" * 28
        self.metadata.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Desktop metadata"):
            native.verify_pair(*pair)

    def test_different_launcher_and_missing_runtime_rejected(self):
        pair = self.fixture(native.WINDOWS)
        _, launcher, _ = pair
        (launcher / "coreclr.dll").unlink()
        with self.assertRaisesRegex(ValueError, "runtime resource"):
            native.verify_pair(*pair)
        (launcher / "launcher.manifest.json").write_text('{"version":"9.9.9"}')
        with self.assertRaisesRegex(ValueError, "different Desktop"):
            native.verify_pair(*pair)
        (launcher / "RELEASE_INFO.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "Launcher metadata"):
            native.verify_pair(*pair)

    def test_extract_windows_pair_from_separate_zip_roots(self):
        pair = self.fixture(native.WINDOWS)
        actual = []
        for source in pair[:2]:
            archive = source.with_suffix(".zip")
            with zipfile.ZipFile(archive, "w") as stream:
                for path in source.rglob("*"):
                    if path.is_file():
                        stream.write(path, path.relative_to(self.root).as_posix())
            actual.append(native.extract(archive, self.root / ("check-" + source.name), source.name, native.WINDOWS))
        native.verify_pair(*actual, pair[2])

    def test_unexpected_and_escaping_archive_paths_are_rejected(self):
        for name in ("launcher/../other", "other/file", "/launcher/file", "launcher/a:b", "launcher/a\\b"):
            with self.subTest(name=name):
                archive = self.root / "bad.zip"
                with zipfile.ZipFile(archive, "w") as stream:
                    # Preserve the raw entry name on Windows as well as POSIX.
                    entry = zipfile.ZipInfo()
                    entry.filename = name
                    stream.writestr(entry, b"x")
                with zipfile.ZipFile(archive) as stream:
                    self.assertEqual(stream.infolist()[0].orig_filename, name)
                with self.assertRaisesRegex(ValueError, "Unexpected archive path"):
                    native.extract(archive, self.root / "out", "launcher", native.WINDOWS)

    def test_apple_framework_links_cannot_escape_or_redirect_extraction(self):
        for path, target in (("launcher/link", "../escape"), ("launcher/link", "/outside"),
                             ("launcher/link", "valid")):
            archive = self.root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as stream:
                item = zipfile.ZipInfo(path)
                item.create_system = 3
                item.external_attr = 0o120777 << 16
                stream.writestr(item, target)
                stream.writestr("launcher/link/file", b"x")
            with self.assertRaisesRegex(ValueError, "link|Link"):
                native.extract(archive, self.root / "out", "launcher", native.MAC)

    def test_macos_uses_ditto_for_both_archives(self):
        archive = self.root / "launcher.zip"
        output = self.root / "check"
        with zipfile.ZipFile(archive, "w") as stream:
            stream.writestr("launcher/file", b"fixture")
        with patch.object(native, "run", side_effect=lambda *args: (output / "launcher").mkdir()) as run:
            self.assertEqual(native.extract(archive, output, "launcher", native.MAC), output / "launcher")
        run.assert_called_once_with("ditto", "-x", "-k", archive, output)

    def test_checksum_changes_if_installer_changes(self):
        path = self.root / "downloaded-file"
        path.write_bytes(b"abc")
        self.assertEqual(native.digest(path),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  downloaded-file\n")
        before = native.digest(path)
        path.write_bytes(b"abcd")
        self.assertNotEqual(native.digest(path), before)


class LaunchServicesChecks(unittest.TestCase):
    def test_require_named_process_confirmation_even_if_open_exits_zero(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            with patch.object(native, "run") as run:
                with self.assertRaises(TimeoutError):
                    native.verify_launch_services(folder / "App.app", folder, "0.4.0", timeout=0)
            self.assertNotIn("-W", run.call_args.args)
            self.assertIn("--verify-bundle", run.call_args.args)

    def test_launch_services_checks_actual_version_and_never_reuses_old_output(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            def launch(*args):
                path = args[args.index("--stdout") + 1]
                path.write_text("Launcher bundle verified: Operator Complex 0.4.0\n")
            with patch.object(native, "run", side_effect=launch):
                native.verify_launch_services(folder / "App.app", folder, "0.4.0", timeout=0)
                with self.assertRaises(FileExistsError):
                    native.verify_launch_services(folder / "App.app", folder, "0.4.0", timeout=0)
                (folder / "launch-services.log").unlink()
                with self.assertRaises(TimeoutError):
                    native.verify_launch_services(folder / "App.app", folder, "0.5.0", timeout=0)


if __name__ == "__main__":
    unittest.main()
