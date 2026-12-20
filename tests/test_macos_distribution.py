"""Exercise the strict macOS verifier's failure paths without Apple credentials."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
import plistlib
import shutil
from subprocess import CompletedProcess, TimeoutExpired
import tempfile
import unittest
from unittest.mock import patch

from scripts import verify_macos_distribution as verifier


TEAM = "ABCD123456"


def assessment(verdict=True, source="Notarized Developer ID", **authority):
    return plistlib.dumps({
        "assessment:verdict": verdict,
        "assessment:authority": {"assessment:authority:source": source, **authority},
    })


class MacDistributionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.image = Path(directory.name) / "input.dmg"
        self.image.write_bytes(b"mock image bytes")
        self.calls = []
        self.fail = None
        self.timeout = None
        self.signed_team = TEAM
        self.status = b"assessments enabled\n"
        self.open_policy = self.app_policy = assessment()
        self.layout = None
        self.fake_links = {}
        self.mount_metadata = None
        patcher = patch.object(verifier.subprocess, "run", side_effect=self.run_native)
        self.command = patcher.start()
        self.addCleanup(patcher.stop)
        # Windows runners may lack permission to create symlinks. Represent
        # their behavior in the disposable filesystem model instead.
        real_resolve = Path.resolve

        def resolve(path, strict=False):
            for link, destination in self.fake_links.items():
                if path.is_relative_to(link):
                    return real_resolve(destination / path.relative_to(link), strict=strict)
            return real_resolve(path, strict=strict)

        for name, effect in (("is_symlink", self.fake_links.__contains__),
                             ("readlink", self.fake_links.__getitem__), ("resolve", resolve)):
            patcher = patch.object(Path, name, autospec=True, side_effect=effect)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_native(self, args, *, stdin, capture_output, timeout):
        self.assertEqual(stdin, verifier.subprocess.DEVNULL)
        self.assertTrue(capture_output)
        self.calls.append(args)
        tool, action = args[:2]
        if self.timeout == (tool, action):
            raise TimeoutExpired(args, timeout)
        if self.fail == (tool, action):
            return CompletedProcess(args, 1, b"", b"rejected by native tool")
        stdout, stderr = b"", b""
        if tool == verifier.CODESIGN:
            self.assertEqual(action, "--verify")
            self.assertTrue(args[-2].startswith("-R=anchor apple generic"))
            if f'certificate leaf[subject.OU] = "{self.signed_team}"' not in args[-2]:
                return CompletedProcess(args, 1, b"", b"code failed to satisfy specified code requirement(s)")
        elif tool == verifier.SPCTL and action == "--status":
            stderr = self.status
        elif tool == verifier.SPCTL and action == "--assess":
            stdout = self.open_policy if "open" in args else self.app_policy
        elif tool == verifier.XCRUN:
            self.assertEqual(args[1:3], ("stapler", "validate"))
        elif tool == verifier.HDIUTIL and action == "attach":
            self.mount = args[args.index("-mountpoint") + 1]
            self.addCleanup(shutil.rmtree, self.mount, True)
            app = self.mount / verifier.APP
            link = self.mount / "Applications"
            link.touch()
            self.fake_links[link] = Path("/Applications")
            runtime = app / "Contents/Resources/Runtime"
            desktop = runtime / (verifier.DESKTOP + ".app")
            desktop.mkdir(parents=True)
            launcher = runtime / "launcher" / verifier.HOST
            launcher.parent.mkdir()
            launcher.touch()
            if self.layout == "extra app":
                (self.mount / "Unexpected.app").mkdir()
            elif self.layout == "link to different directory":
                self.fake_links[link] = self.image.parent
            elif self.layout == "symlinked application":
                self.fake_links[app] = self.image.parent / verifier.APP
            elif self.layout == "symlinked runtime":
                self.fake_links[runtime] = self.image.parent / "Runtime"
            else:
                self.assertIsNone(self.layout)
            stdout = self.mount_metadata or plistlib.dumps({"system-entities": [
                {"dev-entry": "/dev/disk20"}, {"dev-entry": "/dev/disk20s1", "mount-point": str(self.mount)},
            ]})
        elif tool == verifier.HDIUTIL and action == "detach":
            self.assertEqual(args[-1], self.mount)
            self.assertEqual(timeout, 30)
            for entry in self.mount.iterdir():
                if entry.is_file():
                    entry.unlink()
                else:
                    shutil.rmtree(entry)
        else:
            self.assertEqual((tool, action), (verifier.HDIUTIL, "verify"))
        return CompletedProcess(args, 0, stdout, stderr)

    def test_only_checked_copy_is_mounted_and_bundle_checks_use_expected_identity(self):
        evidence = verifier.verify(self.image, TEAM)
        self.assertEqual(evidence["sha256"], sha256(self.image.read_bytes()).hexdigest())
        self.assertEqual(evidence["team_id"], TEAM)
        signatures = [call for call in self.calls if call[0] == verifier.CODESIGN]
        self.assertEqual(len(signatures), 4)
        for call in signatures:
            requirement = call[-2].removeprefix("-R=")
            self.assertIn(f'certificate leaf[subject.OU] = "{TEAM}"', requirement)
            self.assertIn("anchor apple generic", requirement)
            self.assertIn("certificate leaf[field.1.2.840.113635.100.6.1.13] exists", requirement)
        self.assertIn('identifier "org.operatorcomplex.launcher"', signatures[1][-2])
        self.assertIn('identifier "ru.operatorcomplex.newinterface"', signatures[2][-2])
        attach = next(call for call in self.calls if call[:2] == (verifier.HDIUTIL, "attach"))
        self.assertEqual(attach[-1], signatures[0][-1])
        self.assertNotEqual(attach[-1], self.image)
        self.assertIn("-readonly", attach)
        self.assertIn("-noautoopen", attach)
        self.assertEqual(self.calls[-1][:2], (verifier.HDIUTIL, "detach"))
        self.assertFalse(self.mount.exists())

    def test_invalid_team_id_never_invokes_an_apple_tool(self):
        for team in ("", "abcd123456", 'ABCD12345"', "ABCD1234567"):
            with self.subTest(team=team), self.assertRaisesRegex(ValueError, "Apple Team ID"):
                verifier.verify(self.image, team)
        self.command.assert_not_called()

    def test_failed_dmg_signature_returns_one_before_mount_or_policy(self):
        self.fail = (verifier.CODESIGN, "--verify")
        output, error = io.StringIO(), io.StringIO()
        with patch.object(verifier.sys, "platform", "darwin"), redirect_stdout(output), redirect_stderr(error):
            result = verifier.main([str(self.image), "--team-id", TEAM])
        self.assertEqual(result, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertTrue(error.getvalue().startswith("DMG signature failed (exit 1):"))
        self.assertEqual(len(self.calls), 1)

    def test_native_requirement_rejects_another_valid_team_id(self):
        with self.assertRaisesRegex(ValueError, "DMG signature failed .*specified code requirement"):
            verifier.verify(self.image, "ZZZZ999999")
        self.assertEqual([call[:2] for call in self.calls], [(verifier.CODESIGN, "--verify")])

    def test_disabled_gatekeeper_never_reaches_mount(self):
        self.status = b"assessments disabled\n"
        with self.assertRaisesRegex(ValueError, "not enabled"):
            verifier.verify(self.image, TEAM)
        self.assertEqual([call[:2] for call in self.calls],
                         [(verifier.CODESIGN, "--verify"), (verifier.SPCTL, "--status")])

    def test_zero_exit_with_bad_dmg_assessment_stops_before_mount(self):
        for evidence in (assessment(False), assessment(1), assessment(source="Developer ID"),
                         assessment(**{"assessment:authority:override": "security disabled"}),
                         plistlib.dumps({"assessment:verdict": True}), b"accepted\n"):
            with self.subTest(evidence=evidence):
                self.calls.clear()
                self.open_policy = evidence
                with self.assertRaisesRegex(ValueError, "DMG Gatekeeper assessment"):
                    verifier.verify(self.image, TEAM)
                self.assertEqual(self.calls[-1][:2], (verifier.SPCTL, "--assess"))

    def test_failing_staple_validation_stops_before_mount(self):
        self.fail = (verifier.XCRUN, "stapler")
        with self.assertRaisesRegex(ValueError, "Stapled DMG ticket failed"):
            verifier.verify(self.image, TEAM)
        self.assertFalse(any(call[0] == verifier.HDIUTIL for call in self.calls))

    def test_bad_layout_does_not_assess_or_run_apps_and_detaches(self):
        for scenario in ("extra app", "link to different directory", "symlinked application", "symlinked runtime"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                self.image = Path(directory) / "candidate.dmg"
                self.image.touch()
                self.calls.clear()
                self.layout = scenario
                with self.assertRaisesRegex(ValueError, "Unexpected Operator Complex DMG layout"):
                    verifier.verify(self.image, TEAM)
                self.assertEqual(sum(call[0] == verifier.CODESIGN for call in self.calls), 1)
                self.assertEqual(self.calls[-1][:2], (verifier.HDIUTIL, "detach"))

    def test_incomplete_mount_metadata_detaches_without_assessing_app(self):
        self.mount_metadata = plistlib.dumps({"system-entities": [{"mount-point": "/Volumes/Unexpected"}]})
        with self.assertRaisesRegex(ValueError, "private mount point"):
            verifier.verify(self.image, TEAM)
        self.assertEqual(self.calls[-1][:2], (verifier.HDIUTIL, "detach"))

    def test_failed_app_policy_detaches_and_never_returns_evidence(self):
        self.app_policy = assessment(False)
        with self.assertRaisesRegex(ValueError, "App Gatekeeper assessment"):
            verifier.verify(self.image, TEAM)
        self.assertEqual(self.calls[-1][:2], (verifier.HDIUTIL, "detach"))

    def test_failed_detach_never_returns_success_or_removes_mounted_contents(self):
        self.timeout = (verifier.HDIUTIL, "detach")
        with self.assertRaisesRegex(ValueError, "Detach DMG"):
            verifier.verify(self.image, TEAM)
        self.assertTrue((self.mount / verifier.APP).exists())
