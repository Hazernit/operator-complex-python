"""Regression checks for the desktop migration and its import boundaries."""
import ast
from graphlib import CycleError, TopologicalSorter
import importlib
from importlib.util import find_spec, resolve_name
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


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

    def test_only_compatibility_modules_cross_desktop_boundaries(self):
        imports = desktop_imports()
        allowed = {("frontend.__main__", "operator_stub.__main__"),
                   ("operator_stub.design", "frontend.desktop.design"),
                   ("operator_stub.panels", "frontend.desktop.recordings_panel"),
                   ("operator_stub.panels", "frontend.desktop.simulation_page")}
        cross = {(module, name) for module, names in imports.items() for name in names & imports.keys()
                 if module.split(".", 1)[0] != name.split(".", 1)[0]}
        self.assertEqual(cross - allowed, set())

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
