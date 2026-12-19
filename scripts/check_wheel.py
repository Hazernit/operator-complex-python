"""Build a wheel from the sdist and exercise it in a runtime-only environment."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from unittest.mock import patch
import venv
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def verify_installed(version):
    from importlib.metadata import distribution
    from importlib.util import find_spec

    from PySide6.QtWidgets import QApplication
    from frontend.desktop import design as desktop
    from operator_stub import design as legacy
    from operator_stub.sensor_data import load_recording
    from operator_stub.ui import OperatorWindow

    prefix = Path(sys.prefix).resolve()
    project = distribution("operator-complex-stub")
    assert project.version == version, project.version
    assert not Path.cwd().resolve().is_relative_to(ROOT), Path.cwd()
    for module_name in ("backend", "simulation", "fastapi", "pytest", "PyInstaller",
                        "build", "tzdata", "PySide6.QtWebEngineCore"):
        assert find_spec(module_name) is None, f"Unexpected Desktop runtime dependency: {module_name}"
    for module in (desktop, legacy, sys.modules[OperatorWindow.__module__]):
        path = Path(module.__file__).resolve()
        assert path.is_relative_to(prefix), path
    assert all(getattr(legacy, name) is getattr(desktop, name) for name in legacy.__all__)

    app = QApplication([])
    window = OperatorWindow()
    try:
        assert window.example_choice.count() > 0
        for index in range(window.example_choice.count()):
            window.example_choice.setCurrentIndex(index)
            with patch.object(window, "_open_sensor_file") as open_file:
                window.sensor_example_button.click()
                open_file.assert_called_once()
            path = open_file.call_args.args[0].resolve()
            assert path.is_relative_to(Path(legacy.__file__).resolve().parent), path
            assert load_recording(path).frames, path
            print(f"Installed recording verified: {path.name}", flush=True)
    finally:
        window.close()
        app.quit()
    print(f"Installed wheel {project.version} verified: {desktop.__file__}", flush=True)


def check_wheel():
    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env.update(PYTHONNOUSERSITE="1", QT_QPA_PLATFORM="offscreen")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    with tempfile.TemporaryDirectory(prefix="operator-wheel-") as temp:
        directory = Path(temp)

        def run(*command):
            subprocess.run(command, cwd=directory, env=env, check=True, timeout=300)

        run(sys.executable, "-I", "-m", "build", "--outdir", directory, ROOT)
        wheel, = directory.glob("*.whl")
        with ZipFile(wheel) as archive:
            roots = {name.split("/", 1)[0] for name in archive.namelist()}
            name, wheel_version, *_ = wheel.stem.split("-")
            assert roots == {"operator_stub", "frontend", f"{name}-{wheel_version}.dist-info"}, roots

        environment = directory / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        scripts = environment / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        launcher = scripts / ("operator-stub.exe" if os.name == "nt" else "operator-stub")
        run(python, "-I", "-m", "pip", "install", wheel)
        run(python, "-I", "-m", "pip", "check")
        run(launcher, "--smoke-test")
        run(python, "-I", "-m", "frontend", "--smoke-test")
        run(python, "-I", "-m", "operator_stub", "--smoke-test")
        run(launcher, "--dashboard-fixture", "--smoke-test")
        run(python, "-I", Path(__file__).resolve(), "--installed-version", version)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed-version", help="Verify an already installed wheel in this interpreter")
    args = parser.parse_args()
    if args.installed_version:
        verify_installed(args.installed_version)
    else:
        check_wheel()
