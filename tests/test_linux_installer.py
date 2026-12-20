"""Portable checks for the Linux DEV installer. Native dpkg smoke runs separately."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from scripts import build_linux_installer as installer


class LinuxInstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.archive = self.root / "input.tar.gz"

    def write_tar(self, *names):
        with tarfile.open(self.archive, "w:gz") as archive:
            for name in names:
                member = tarfile.TarInfo(name)
                member.size = 4
                archive.addfile(member, io.BytesIO(b"data"))
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_extract_only_the_requested_component(self):
        sha = self.write_tar("launcher/manifest.json")
        installer.extract(self.archive, sha, self.bundle, "launcher")
        self.assertEqual((self.bundle / "launcher/manifest.json").read_bytes(), b"data")

    def test_reject_missing_or_wrong_hash_before_extraction(self):
        self.write_tar("launcher/manifest.json")
        for expected in (None, "0" * 64):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, "SHA-256"):
                installer.extract(self.archive, expected, self.bundle, "launcher")
        self.assertEqual(list(self.bundle.iterdir()), [])

    def test_duplicate_checksums_are_ambiguous(self):
        checksums = self.root / "SHA256SUMS.txt"
        entry = "0" * 64 + "  input.tar.gz\n"
        checksums.write_text(entry, encoding="ascii")
        self.assertEqual(installer.checksums(checksums), {"input.tar.gz": "0" * 64})
        checksums.write_text(entry * 2, encoding="ascii")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            installer.checksums(checksums)

    def test_reject_traversal_duplicate_or_sibling_component(self):
        for name in ("../outside", "/absolute", "launcher/../outside", "other/file", "launcher/item"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unexpected archive member"):
                sha = self.write_tar("launcher/item", name)
                installer.extract(self.archive, sha, self.bundle, "launcher")
        self.assertEqual(list(self.bundle.iterdir()), [])

    def test_reject_link_to_another_component(self):
        with tarfile.open(self.archive, "w:gz") as source:
            member = tarfile.TarInfo("launcher/link")
            member.type = tarfile.SYMTYPE
            member.linkname = "../../outside"
            source.addfile(member)
        sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        with self.assertRaises(tarfile.FilterError):
            installer.extract(self.archive, sha, self.bundle, "launcher")
        self.assertEqual(list(self.bundle.iterdir()), [])

    def test_tag_commit_and_manifest_must_agree(self):
        tag = "v0.4.0-dev.20261219T204624Z.r197.a1.e2ec6f046ed4"
        desktop = self.bundle / installer.DESKTOP
        launcher = self.bundle / "launcher"
        desktop.mkdir()
        launcher.mkdir()
        meta = {"release_tag": tag, "source_commit": "a" * 40, "version": "0.4.0", "built_on": "Linux",
                "architecture": "x86_64", "edition": "new-interface"}
        info = desktop / "RELEASE_INFO.json"
        info.write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError, "Desktop metadata"):
            installer.verify_bundle(self.bundle, tag, "0.4.0", "0.1.0")
        meta["source_commit"] = tag[-12:] + "b" * 28
        info.write_text(json.dumps(meta))
        other = {"component": "launcher", "version": "0.1.0", "tag": "old", "target": "Linux-x64"}
        launcher_info = launcher / "RELEASE_INFO.json"
        launcher_info.write_text(json.dumps(other))
        with self.assertRaisesRegex(ValueError, "Launcher metadata"):
            installer.verify_bundle(self.bundle, tag, "0.4.0", "0.1.0")
        other["tag"] = tag
        launcher_info.write_text(json.dumps(other))
        (launcher / "launcher.manifest.json").write_text('{"version":"0.3.0"}')
        with self.assertRaisesRegex(ValueError, "Launcher manifest"):
            installer.verify_bundle(self.bundle, tag, "0.4.0", "0.1.0")
