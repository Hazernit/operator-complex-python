"""Regression checks for the migration scaffold, not component integration."""
import importlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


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
