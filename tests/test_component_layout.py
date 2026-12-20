"""Regression checks for the desktop migration and its import boundaries."""
import ast
from graphlib import CycleError, TopologicalSorter
import importlib
from importlib.util import find_spec, resolve_name
from pathlib import Path
import subprocess
import sys
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


DESKTOP_ALIASES = {
    "__main__": "app",
    **{name: name for name in (
        "dashboard_fixture", "dashboard_live", "fleet_editor", "fleet_page", "fleet_replay",
        "gazebo_lesson", "map_widget", "panels", "presentation", "ui", "workspace",
    )},
}

# Only these runtime APIs may be used by each Desktop module. There is no
# blanket exception for new dependencies or imports from unrelated services.
DESKTOP_RUNTIME = {
    "app": {"launcher_ready", "models"},
    "dashboard_fixture": {"dashboard_data", "dashboard_v1", "models"},
    "dashboard_live": {"dashboard_data", "dashboard_worker"},
    "fleet_editor": {"model_passports"},
    "fleet_page": {"fleet_session"},
    "fleet_replay": {"fleet_session", "lesson_recording"},
    "gazebo_lesson": {"dashboard_data", "dashboard_v2"},
    "map_widget": {"sensor_data", "world"},
    "presentation": {"models"},
    "ui": {"models", "motion", "playback", "recording_loader", "sensor_data", "service"},
    "workspace": {"models"},
}


class RuntimeImports(ast.NodeVisitor):
    def __init__(self, package):
        self.package = package
        self.names = set()

    def visit_If(self, node):
        if ast.unparse(node.test) in {"TYPE_CHECKING", "typing.TYPE_CHECKING"}:
            for statement in node.orelse:
                self.visit(statement)
        else:
            self.generic_visit(node)

    def visit_Import(self, node):
        self.names.update(alias.name for alias in node.names)

    def visit_ImportFrom(self, node):
        module = node.module or ""
        if node.level:
            module = resolve_name("." * node.level + module, self.package)
        self.names.add(module)
        self.names.update(f"{module}.{alias.name}" for alias in node.names)


def desktop_imports():
    modules = {}
    for package in ("frontend", "operator_stub"):
        for path in (ROOT / package).rglob("*.py"):
            relative = path.relative_to(ROOT).with_suffix("")
            if "tests" in relative.parts or "node_modules" in relative.parts:
                continue
            is_package = path.stem == "__init__"
            module = ".".join(relative.parts[:-1] if is_package else relative.parts)
            parent = module.rpartition(".")[0]
            visitor = RuntimeImports(module if is_package else parent)
            visitor.visit(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
            modules[module] = visitor.names
    return modules


class ComponentLayoutTests(unittest.TestCase):
    def test_component_boundaries_are_documented(self):
        for name in ("frontend", "backend", "contracts", "adapters", "simulation"):
            with self.subTest(component=name):
                self.assertTrue((ROOT / name / "README.md").is_file())
        self.assertTrue((ROOT / "docs" / "ADR-001-component-architecture.md").is_file())

    def test_frontend_entry_reuses_existing_runtime(self):
        frontend = importlib.import_module("frontend.__main__")
        legacy = importlib.import_module("operator_stub.__main__")
        self.assertIs(frontend.main, legacy.main)
        self.assertIs(importlib.import_module("main").main, legacy.main)

    def test_legacy_requirements_match_desktop_runtime_metadata(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        self.assertCountEqual(
            project["dependencies"],
            [line.replace('"', "'") for line in requirements if line and not line.startswith("#")],
        )

    def test_desktop_does_not_import_separate_components(self):
        forbidden = {"adapters", "backend", "contracts", "installer", "launcher", "simulation"}
        imports = desktop_imports()
        cross = {(module, name) for module, names in imports.items() for name in names
                 if name.split(".", 1)[0] in forbidden}
        self.assertEqual(cross, set())

    def test_desktop_runtime_imports_are_acyclic(self):
        imports = desktop_imports()
        graph = {module: sorted((names & imports.keys()) - {module}) for module, names in imports.items()}
        try:
            tuple(TopologicalSorter(graph).static_order())
        except CycleError as error:
            self.fail("Runtime import cycle: " + " -> ".join(error.args[1]))

    def test_only_declared_desktop_dependencies_cross_the_boundary(self):
        imports = desktop_imports()
        allowed = {("frontend.__main__", "operator_stub.__main__"),
                   ("operator_stub.design", "frontend.desktop.design")}
        for source, target in DESKTOP_ALIASES.items():
            allowed.add((f"operator_stub.{source}", "frontend.desktop"))
            allowed.add((f"operator_stub.{source}", f"frontend.desktop.{target}"))
        for module, dependencies in DESKTOP_RUNTIME.items():
            allowed.update((f"frontend.desktop.{module}", f"operator_stub.{dep}") for dep in dependencies)
        cross = {(module, name) for module, names in imports.items() for name in names & imports.keys()
                 if module.split(".", 1)[0] != name.split(".", 1)[0]}
        self.assertEqual(cross, allowed)

    def test_legacy_modules_do_not_reimplement_a_view_or_import_a_service(self):
        for name in DESKTOP_ALIASES:
            with self.subTest(module=name):
                path = ROOT / "operator_stub" / (name + ".py")
                tree = ast.parse(path.read_text(encoding="utf-8"))
                self.assertFalse(any(isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                                     for node in ast.walk(tree)))
                visitor = RuntimeImports("operator_stub")
                visitor.visit(tree)
                self.assertEqual(visitor.names, {"sys", "frontend.desktop",
                                                 "frontend.desktop." + DESKTOP_ALIASES[name]})

    def test_runtime_keeps_workers_but_not_qt_views(self):
        widgets = {(module, name) for module, dependencies in desktop_imports().items()
                   if module.startswith("operator_stub.") for name in dependencies
                   if name.startswith("PySide6.QtWidgets")}
        self.assertEqual(widgets, set())

    @unittest.skipUnless(find_spec("PySide6"), "PySide6 not installed")
    def test_both_import_orders_share_one_implementation_in_a_fresh_interpreter(self):
        probe = """
from importlib import import_module
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
for old, new in ALIASES.items():
    first = 'operator_stub.' + old
    second = 'frontend.desktop.' + new
    if sys.argv[2] == 'canonical':
        first, second = second, first
    a, b = import_module(first), import_module(second)
    if a is not b or Path(a.__file__).resolve().parent != Path(sys.argv[1]) / 'frontend/desktop':
        raise AssertionError((first, second, a, b))
if import_module('frontend.desktop.ui').OperatorWindow.__module__ != 'frontend.desktop.ui':
    raise AssertionError('The window must be defined in Desktop')
if import_module('operator_stub.dashboard_live').LiveSource.__module__ != 'operator_stub.dashboard_worker':
    raise AssertionError('The network worker must remain in the runtime')
"""
        for order in ("canonical", "legacy"):
            with self.subTest(first=order):
                result = subprocess.run(
                    [sys.executable, "-I", "-c", probe.replace("ALIASES", repr(DESKTOP_ALIASES)),
                     str(ROOT), order], text=True, capture_output=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(find_spec("PySide6"), "PySide6 not installed")
    def test_legacy_qt_design_exports_the_desktop_implementation(self):
        desktop = importlib.import_module("frontend.desktop.design")
        legacy = importlib.import_module("operator_stub.design")

        for name in (
            "COLORS", "MOTION", "SPACE", "STYLE",
            "FleetCardWidget", "PlatformDelegate", "Sparkline", "draw_symbol", "icon",
        ):
            with self.subTest(export=name):
                self.assertIs(getattr(legacy, name), getattr(desktop, name))
