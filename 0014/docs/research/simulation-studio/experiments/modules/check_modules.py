"""Cross-check synthetic module choices using the repository's two Runtime v1 consumers."""
import argparse
import csv
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]


def plans(root):
    original = json.loads((root / "contracts/runtime/v1/examples/simulation.json").read_text())
    base = deepcopy(original)
    distro, install = base["distribution"], base["installation"]
    profile = distro["profiles"]["simulation"]
    # Component IDs denote test roles only. No packages, launchers or binaries are provided.
    profile["required_components"] = ["desktop", "simulation"]
    profile["optional_components"] += ["gazebo", "webots", "ros-addon"]
    distro["components"]["simulation"]["depends_on"] = ["desktop"]
    template = distro["components"].pop("scene-runtime")
    install["components"].pop("scene-runtime")
    base["session"]["components"].pop("scene-runtime")
    for role, parent in (("gazebo", "simulation"), ("webots", "simulation"), ("ros-addon", "gazebo")):
        spec = deepcopy(template)
        spec["entrypoint"]["path"] = f"test/{role}"
        spec["depends_on"] = [parent]
        distro["components"][role] = spec
        install["components"][role] = spec["version"]
    base["configuration"]["enabled_optional_components"] = ["webots"]
    selected = ["desktop", "simulation", "webots"]
    base["session"]["components"]["webots"] = {"state": "ready", "health": "healthy"}

    # Use only the operation names that both original test readers implement.
    def case(name, expected="ok", operation="plan", *, doc=base, order=None, changes=None, **extra):
        return dict(name=name, expected=expected, operation=operation, doc=deepcopy(doc),
                    order=order, changes=changes or {}, **extra)

    enabled = "configuration/enabled_optional_components"
    yield case("original-simulation", doc=original, order=["desktop", "scene-runtime", "simulation"])
    yield case("desktop-from-full", changes={"configuration/profile": "desktop", enabled: []}, order=["desktop"])
    yield case("webots-alone", order=selected)
    yield case("gazebo-and-ros", changes={enabled: ["ros-addon", "gazebo"]},
               order=["desktop", "simulation", "gazebo", "ros-addon"])
    yield case("webots-without-gazebo", order=selected, changes={
        "installation/components": {key: ver for key, ver in install["components"].items()
                                    if key not in {"gazebo", "ros-addon"}}})
    yield case("no-engine", changes={enabled: []}, order=["desktop", "simulation"])
    yield case("both-engines", changes={enabled: ["gazebo", "webots"]},
               order=["desktop", "simulation", "gazebo", "webots"])
    yield case("ignored-provider", changes={"configuration/provider_id": "gazebo"}, order=selected)
    yield case("ignored-provider-original", doc=original, changes={"configuration/provider_id": "webots"},
               order=["desktop", "scene-runtime", "simulation"])
    yield case("uninstalled-option", "component_unavailable", changes={enabled: ["lesson-viewer"]})
    yield case("not-enabled-dependency", "missing_dependency", changes={enabled: ["ros-addon"]})
    yield case("not-installed-dependency", "missing_dependency", changes={
        "installation/components": {key: ver for key, ver in install["components"].items() if key != "gazebo"}})
    yield case("cycle-unused", "dependency_cycle", changes={
        "distribution/components/gazebo/depends_on": ["ros-addon"]})
    yield case("unknown-edge", "unknown_dependency", changes={
        "distribution/components/ros-addon/depends_on": ["absent"]})
    yield case("required-depends-on-optional", "invalid_profile", changes={
        "distribution/components/simulation/depends_on": ["desktop", "report-viewer"]})
    yield case("third-profile", "invalid_document", changes={"configuration/profile": "webots"})
    yield case("v2-config", "unsupported_version", changes={"configuration/schema_version": 2})
    yield case("no-entrypoint", "invalid_document", changes={
        "distribution/components/webots": {"version": "1.0.0", "depends_on": [], "resources": []}})
    yield case("missing-simulation-role", "missing_required_component", changes={
        "distribution/profiles/simulation/required_components": ["desktop"]})
    yield case("installed-desktop-only", "profile_unavailable", changes={
        "installation/profile": "desktop", "installation/components": {"desktop": "0.4.0"}})
    yield case("stale-unused-version-desktop", "installation_mismatch", changes={
        "configuration/profile": "desktop", enabled: [], "installation/components/gazebo": "1.0.1"})
    yield case("wrong-release", "installation_mismatch", changes={"installation/release_id": "other"})
    for target in ("Windows-x64", "macOS-arm64"):
        yield case("matching-" + target, order=selected, changes={
            "distribution/target": target, "installation/target": target})
    yield case("wrong-target", "installation_mismatch", changes={"installation/target": "macOS-arm64"})
    yield case("foreign-config", "foreign_installation", changes={
        "configuration/installation_id": "e1370867-f020-434d-9d83-3651697445db"})
    yield case("repeat-option", "invalid_document", changes={enabled: ["webots", "webots"]})
    yield case("ready-with-failed-option", operation="snapshot", changes={
        "session/components/webots": {"state": "failed", "health": "unhealthy"}})
    yield case("ready-with-pending-option", operation="snapshot", changes={
        "session/components/webots": {"state": "pending", "health": "unknown"}})
    yield case("failed-required", "premature_ready", "snapshot", changes={
        "session/components/simulation": {"state": "failed", "health": "unhealthy"}})
    yield case("another-engine", "session_mismatch", "snapshot", changes={enabled: ["gazebo"]})
    yield case("old-generation", "generation_mismatch", "consume", changes={"event/generation": 1})
    yield case("wrong-sender", "foreign_component", "consume", changes={"event/component": "gazebo"})
    yield case("replayed-sequence", "stale_event", "consume", last_sequence=3)
    yield case("late-option-default-reader", "unexpected_ready", "consume", changes={
        "session/components/webots": {"state": "starting", "health": "unknown"},
        "event": dict({k: v for k, v in base["event"].items() if k != "health"},
                      component="webots", event="ready")})
    yield case("foreign-attempt", "foreign_launch", "consume", changes={
        "event/launch_id": "c1b2aa1c-927e-4e1f-b135-01bf3de256a0"})


def prepare(root, work):
    shutil.copy2(root / "global.json", work)
    ignore = shutil.ignore_patterns("bin", "obj", "__pycache__", "TestResults")
    for folder in ("contracts/runtime/v1", "runtime", "tests/runtime", "tests/runtime-manager"):
        shutil.copytree(root / folder, work / folder, ignore=ignore)
    cases = []
    for case in plans(root):
        example = "audit-" + case["name"]
        data = case.pop("doc")
        if case["order"] is None:
            del case["order"]
        file = work / "contracts/runtime/v1/examples" / (example + ".json")
        file.write_text(json.dumps(data), encoding="utf-8")
        cases.append(dict(example=example, **case))
    (work / "tests/runtime/cases.json").write_text(json.dumps(cases), encoding="utf-8")
    return cases


def run(work, env, *argv):
    result = subprocess.run(argv, cwd=work, env=env, text=True, capture_output=True, timeout=180)
    if result.returncode:
        raise RuntimeError(f"{argv[0]} exited with {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("--nuget-source", type=Path, help="Local NuGet feed containing locked packages")
    parser.add_argument("--python-only", action="store_true")
    parser.add_argument("--manager", action="store_true", help="Run .NET manager and synthetic bundle tests")
    args = parser.parse_args()
    if args.manager and args.python_only:
        parser.error("--manager requires .NET")
    with tempfile.TemporaryDirectory(prefix="oc-module-check-") as tmp:
        work = Path(tmp)
        cases = prepare(args.root.resolve(), work)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", DOTNET_CLI_HOME=tmp,
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", NUGET_HTTP_CACHE_PATH=str(work / "http"))
        python = run(work, env, sys.executable, "-B", "tests/runtime/check_fixtures.py")
        if args.python_only:
            print(python, end="")
            return

        def build(project):
            restore = ["dotnet", "restore", project, "--locked-mode"]
            if args.nuget_source:
                restore += ["--source", str(args.nuget_source.resolve()),
                            "--packages", str(work / "packages"), "-p:NuGetAudit=false"]
            run(work, env, *restore)
            run(work, env, "dotnet", "build", project, "--no-restore", "-c", "Release",
                "--disable-build-servers")

        build("tests/runtime/Runtime.Contracts.Checks.csproj")
        dotnet = run(work, env, "dotnet", "tests/runtime/bin/Release/net10.0/Runtime.Contracts.Checks.dll")
        expected = [f"{c['name']}\t{c['expected']}" for c in cases]
        if python.splitlines() != expected or dotnet.splitlines() != expected:
            raise RuntimeError("Unexpected rows or disagreement between reference readers")
        if args.manager:
            project = "tests/runtime-manager/OperatorComplex.Runtime.Tests.csproj"
            test_dir = work / "tests/runtime-manager"
            shutil.copy2(args.root.resolve() / "launcher/Services/RuntimeBundle.cs", test_dir)
            shutil.copy2(HERE / "ModuleBundleTests.cs", test_dir)
            build(project)
            result = run(work, env, "dotnet", "test", project, "--no-build",
                         "--no-restore", "--configuration", "Release")
            print(result, file=sys.stderr)
        output = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        output.writerow(["case", "operation", "expected", "python", "dotnet", "checked_order"])
        for case, py, net in zip(cases, python.splitlines(), dotnet.splitlines()):
            output.writerow([case["name"], case["operation"], case["expected"], py.split("\t")[1],
                             net.split("\t")[1], ",".join(case.get("order", [])) or "-"])


if __name__ == "__main__":
    main()
