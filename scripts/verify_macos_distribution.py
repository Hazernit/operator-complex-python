"""Verify a Developer ID-signed Operator Complex DMG on macOS without launching it."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from xml.parsers.expat import ExpatError

if __package__:
    from .build_native_installer import APP, DESKTOP, HOST
else:
    from build_native_installer import APP, DESKTOP, HOST


SPCTL = "/usr/sbin/spctl"
CODESIGN = "/usr/bin/codesign"
HDIUTIL = "/usr/bin/hdiutil"
XCRUN = "/usr/bin/xcrun"
TEAM_ID = re.compile(r"[A-Z0-9]{10}")
NOTARIZED = "Notarized Developer ID"
OVERRIDE = "assessment:authority:override"


def native(stage, *args, timeout=180):
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(f"{stage} failed: {error}") from error
    if result.returncode:
        output = (result.stderr or result.stdout).decode("utf-8", errors="replace").strip()
        raise ValueError(f"{stage} failed (exit {result.returncode}): {output!r}")
    return result


def plist(data, stage):
    try:
        parsed = plistlib.loads(data)
    except (ExpatError, ValueError, TypeError, plistlib.InvalidFileException) as error:
        raise ValueError(f"{stage} returned an invalid property list") from error
    if not isinstance(parsed, dict):
        raise ValueError(f"{stage} returned an unexpected property list")
    return parsed


def verify_signature(stage, target, requirement, *, bundle_id=None):
    options = []
    if bundle_id:
        options = ["--deep"]
        requirement += f' and identifier "{bundle_id}" and info[CFBundleIdentifier] = "{bundle_id}"'
    native(stage, CODESIGN, "--verify", "--strict", *options, f"-R={requirement}", target)


def assess(stage, target, assessment_type, *options):
    result = native(stage, SPCTL, "--assess", "--type", assessment_type, "--raw", *options, target)
    assessment = plist(result.stdout, stage)
    authority = assessment.get("assessment:authority")
    if (assessment.get("assessment:verdict") is not True or not isinstance(authority, dict)
            or authority.get("assessment:authority:source") != NOTARIZED
            or OVERRIDE in authority or OVERRIDE in assessment):
        raise ValueError(f"{stage} did not return an affirmative Notarized Developer ID assessment without override")


def verify_payload(mount, requirement):
    app = mount / APP
    desktop = app / "Contents/Resources/Runtime" / (DESKTOP + ".app")
    launcher = app / "Contents/Resources/Runtime/launcher" / HOST
    link = mount / "Applications"
    if ({entry.name for entry in mount.iterdir()} != {APP, "Applications"}
            or not link.is_symlink() or link.readlink() != Path("/Applications")
            or not app.is_dir() or app.resolve() != app
            or not desktop.is_dir() or desktop.resolve() != desktop
            or not launcher.is_file() or launcher.resolve() != launcher):
        raise ValueError("Unexpected Operator Complex DMG layout")

    verify_signature("App signature", app, requirement, bundle_id="org.operatorcomplex.launcher")
    verify_signature("Desktop signature", desktop, requirement, bundle_id="ru.operatorcomplex.newinterface")
    verify_signature("Launcher signature", launcher, requirement)
    assess("App Gatekeeper assessment", app, "execute")


def verify_mounted_payload(image, requirement):
    # Keep a failed detach outside temporary-tree cleanup. Its mount point can
    # then be inspected without attempting to recursively remove its contents.
    mount = Path(tempfile.mkdtemp(prefix="operator-macos-mount-")).resolve()
    attached = False
    try:
        result = native("Mount DMG", HDIUTIL, "attach", "-readonly", "-nobrowse", "-noautoopen",
                        "-mountpoint", mount, "-plist", image)
        attached = True
        entities = plist(result.stdout, "Mount DMG").get("system-entities", [])
        if not isinstance(entities, list) or any(not isinstance(entity, dict) for entity in entities):
            raise ValueError("Mount DMG returned invalid volume metadata")
        if [entity["mount-point"] for entity in entities if "mount-point" in entity] != [str(mount)]:
            raise ValueError("Mount DMG did not report exactly the private mount point")
        verify_payload(mount, requirement)
    finally:
        if attached or mount.is_mount():
            native(f"Detach DMG at {mount}", HDIUTIL, "detach", mount, timeout=30)
        mount.rmdir()


def verify(dmg, team_id):
    if not TEAM_ID.fullmatch(team_id):
        raise ValueError("Expected a 10-character Apple Team ID (uppercase A–Z and digits)")
    if dmg.suffix.lower() != ".dmg" or dmg.is_symlink() or not dmg.is_file():
        raise ValueError("Provide a regular .dmg file")

    # Apple's Developer ID Application requirement. Validate the Team ID before
    # putting it in the requirement expression passed to Apple's verifier.
    requirement = ("anchor apple generic and certificate 1[field.1.2.840.113635.100.6.2.6] exists "
                   "and certificate leaf[field.1.2.840.113635.100.6.1.13] exists "
                   f'and certificate leaf[subject.OU] = "{team_id}"')
    with tempfile.TemporaryDirectory(prefix="operator-macos-dmg-") as temp:
        image = Path(temp).resolve() / "release.dmg"
        shutil.copyfile(dmg, image)
        image.chmod(0o400)
        verify_signature("DMG signature", image, requirement)
        status = native("Gatekeeper status", SPCTL, "--status", timeout=30)
        if (status.stdout + status.stderr).strip() != b"assessments enabled":
            raise ValueError("Gatekeeper assessments are not enabled")
        assess("DMG Gatekeeper assessment", image, "open", "--context", "context:primary-signature")
        native("Stapled DMG ticket", XCRUN, "stapler", "validate", image)
        native("DMG integrity", HDIUTIL, "verify", image)
        verify_mounted_payload(image, requirement)
        with image.open("rb") as stream:
            sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"file": dmg.name, "sha256": sha256, "team_id": team_id,
            "dmg_policy": NOTARIZED, "app_policy": NOTARIZED, "stapled_dmg": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dmg", type=Path)
    parser.add_argument("--team-id", required=True, help="expected Apple Developer Team ID")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        parser.error("macOS with Apple Developer Tools is required")
    try:
        evidence = verify(args.dmg, args.team_id)
    except (OSError, ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(evidence, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
