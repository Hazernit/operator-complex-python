"""Offscreen interaction tests for the simulation model catalogue editor."""

from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from operator_stub import fleet_editor as editor


class FleetEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.initial = self.root / "Урок для трёх платформ.json"
        self.output = self.root / "Новые модели"
        self.doc = {"schema_version": 1, "models": [
            {"id": "uav", "name": "Полет 1", "color": "#C56023", "scale": 1.0},
            {"id": "ugv", "name": "Робот", "color": "#E7A417"},
            {"id": "usv", "name": "Лаборатория", "color": "#116897", "scale": 0.851},
        ]}
        self.initial.write_text(json.dumps(self.doc, ensure_ascii=False), encoding="utf-8-sig")
        self.ui = editor.FleetEditor(None, self.initial, self.output)
        self.addCleanup(self.ui.deleteLater)
        self.addCleanup(self.ui.close)
        self.ui.show()
        self.app.processEvents()

    def test_edit_decorative_geometry_and_cancel_without_touching_source(self):
        original = {"shape": "box", "size": [.11, .13, .15], "xyz": [0., 0., .1], "color": "#AA4433"}
        row = self.ui.rows["uav"]
        row.set_model(dict(self.doc["models"][0], parts=[original]))
        def edit(accept):
            dialog = self.app.activeModalWidget()
            dialog.add.click()
            dialog.shape.setCurrentIndex(dialog.shape.findData("cylinder"))
            dialog.dimensions[1].setValue(.27)
            dialog.coords[0].setValue(-.17)
            dialog.accept() if accept else dialog.reject()
        QTimer.singleShot(0, lambda: edit(False))
        row.details.click()
        self.assertEqual(row.model()["parts"], [original])
        QTimer.singleShot(0, lambda: edit(True))
        row.details.click()
        self.ui.save.click()
        parts = editor._read(self.ui.saved_path)[0]["parts"]
        self.assertEqual(parts[0], original)
        self.assertEqual(parts[1]["shape"], "cylinder")
        self.assertEqual(parts[1]["size"], [.14, .27])
        self.assertEqual(parts[1]["xyz"], [-.17, 0, .2])

    def test_parts_limit_and_sphere(self):
        dialog = editor.PartEditor(self.ui, "БЭК", [])
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(dialog.remove.isEnabled())
        for _ in range(13):
            dialog.add.click()
        self.assertEqual(len(dialog.parts), 12)
        self.assertFalse(dialog.add.isEnabled())
        dialog.remove.click()
        self.assertTrue(dialog.add.isEnabled())
        dialog.shape.setCurrentIndex(dialog.shape.findData("sphere"))
        self.assertEqual(dialog.parts[-1]["size"], [.14])

    def test_edit_types_color_and_scale_without_touching_original(self):
        original = self.initial.read_bytes()
        row = self.ui.rows["uav"]
        row.name.setText("Съёмка «Озеро»")
        row.scale.setValue(1.25)
        with patch.object(editor.QColorDialog, "getColor", return_value=QColor("#ccbbaa")):
            row.swatch.click()
        self.ui.rows["ugv"].enabled.click()
        self.assertFalse(self.ui.rows["ugv"].name.isEnabled())
        self.ui.save.click()
        self.assertEqual(self.ui.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(self.ui.saved_path.parent, self.output)
        saved = editor._read(self.ui.saved_path)
        self.assertEqual(saved, [
            {"id": "uav", "name": "Съёмка «Озеро»", "color": "#CCBBAA", "scale": 1.25},
            self.doc["models"][2],
        ])
        self.assertEqual(self.initial.read_bytes(), original)
        other = editor._write_copy(self.output, saved)
        self.assertNotEqual(other, self.ui.saved_path)
        self.assertEqual(editor._read(other), saved)

    def test_partial_catalog_keeps_parts_and_can_reenable_missing_platform(self):
        model = self.doc["models"][2]
        model["parts"] = [{"shape": shape, "size": size, "xyz": [0.0, -0.8, 0.8], "color": "#0011FF"}
                          for shape, size in (("box", [0.01, 0.1, 0.6]), ("cylinder", [0.1, 0.2]), ("sphere", [0.05]))]
        source = self.root / "детали.json"
        source.write_text(json.dumps({"schema_version": 1, "models": [model]}), encoding="utf-8")
        with patch.object(editor.QFileDialog, "getOpenFileName", return_value=(str(source), "JSON")):
            self.ui.import_button.click()
        self.assertEqual(self.ui.rows["usv"].details.text(), "3")
        self.assertFalse(self.ui.rows["uav"].enabled.isChecked())
        self.ui.rows["ugv"].enabled.click()
        self.ui.save.click()
        data = editor._read(self.ui.saved_path)
        self.assertEqual(data[0], model)
        self.assertEqual(data[1]["id"], "ugv")
        self.assertNotIn("parts", data[1])

    def test_validation_blocks_empty_selection_and_invalid_fields(self):
        for row in self.ui.rows.values():
            row.enabled.click()
        self.assertFalse(self.ui.save.isEnabled())
        self.assertIn("платформ", self.ui.message.text())
        row = self.ui.rows["uav"]
        row.enabled.click()
        for bad_name in ("", " Имя", "№<1>", "И" * 49):
            row.name.setText(bad_name)
            self.assertFalse(self.ui.save.isEnabled())
        row.name.setText("Борт 2")
        row.color.setText("#ABC")
        self.assertFalse(self.ui.save.isEnabled())
        self.assertIn("#RRGGBB", self.ui.message.text())
        row.color.setText("#A033FF")
        self.assertTrue(self.ui.save.isEnabled())
        self.assertFalse(self.output.exists())

    def test_failed_import_does_not_replace_unsaved_edits(self):
        self.ui.rows["ugv"].name.setText("Новое имя")
        previous = self.ui._models()
        for raw in (b"{", b'{"models":[],"models":[]}', b"x" * (32 * 1024 + 1), b"\xff"):
            self.initial.write_bytes(raw)
            self.ui._load(self.initial)
            self.assertIn("Импорт не удался", self.ui.message.text())
            self.assertEqual(self.ui._models(), previous)
        self.assertFalse(self.output.exists())

    def test_invalid_or_executable_part_descriptions_are_rejected(self):
        part = {"shape": "box", "size": [0.1, 0.2, 0.3], "xyz": [0, 0, 0], "color": "#000000"}
        for overrides in ({"shape": "mesh"}, {"size": [1]}, {"xyz": [0, 0, False]},
                          {"color": "white"}, {"xyz": [0, 0.81, 0]}, {"plugin": "external"}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                doc = deepcopy(self.doc)
                doc["models"][0]["parts"] = [dict(part, **overrides)]
                editor._validate(doc)
        for changes in ({"id": "ugv"}, {"scale": True}, {"scale": 1.26}, {"scale": float("nan")},
                        {"parts": [part] * 13}, {"path": "external.sdf"}):
            doc = deepcopy(self.doc)
            doc["models"][0].update(changes)
            with self.assertRaises(ValueError):
                editor._validate(doc)

    def test_regular_files_only(self):
        with self.assertRaises(ValueError):
            editor._read(self.root)
        if hasattr(os, "mkfifo"):
            pipe = self.root / "pipe"
            os.mkfifo(pipe)
            with self.assertRaises(ValueError):
                editor._read(pipe)
            link = self.root / "link"
            link.symlink_to(self.initial)
            with self.assertRaises(ValueError):
                editor._read(link)

    def test_explicit_reopen_reads_only_the_selected_copy(self):
        old = editor._write_copy(self.output, self.doc["models"][:1])
        new = editor._write_copy(self.output, self.doc["models"][1:])
        before = old.read_bytes()
        with patch.object(editor.QFileDialog, "getOpenFileName", return_value=(str(old), "JSON")) as picker:
            self.ui.open_button.click()
            self.assertEqual(picker.call_args.args[2], str(self.output.resolve()))
        self.assertEqual(self.ui._models(), self.doc["models"][:1])
        self.ui.rows["uav"].name.setText("Новая копия")
        self.ui.save.click()
        self.assertNotIn(self.ui.saved_path, (old, new))
        self.assertEqual(old.read_bytes(), before)
        self.assertEqual(editor._read(new), self.doc["models"][1:])

    def test_reopen_refuses_invalid_files_without_discarding_work(self):
        self.ui.rows["ugv"].name.setText("Правка в форме")
        before = self.ui._models()
        with patch.object(editor.QFileDialog, "getOpenFileName") as picker:
            self.ui.open_button.click()
            picker.assert_not_called()
        self.output.mkdir()
        invalid = self.output / "неверно.json"
        invalid.write_text("{}")
        wrong_type = self.output / "модели.txt"
        wrong_type.write_bytes(self.initial.read_bytes())
        for selected in ("", str(invalid), str(wrong_type), str(self.initial), "//server/share/fleet.json",
                         r"\\server\share\fleet.json"):
            with self.subTest(path=selected), patch.object(editor.QFileDialog, "getOpenFileName",
                                                          return_value=(selected, "JSON")):
                self.ui.open_button.click()
                self.assertEqual(self.ui._models(), before)
                self.assertTrue(self.ui.isVisible())
                self.assertIsNone(self.ui.saved_path)

    def test_bad_output_path_keeps_editor_open(self):
        self.output.write_bytes(b"untouched")
        self.ui.save.click()
        self.assertIsNone(self.ui.saved_path)
        self.assertTrue(self.ui.isVisible())
        self.assertIn("доступ", self.ui.message.text())
        self.assertEqual(self.output.read_bytes(), b"untouched")

    def test_public_dialog_api_accept_and_cancel(self):
        self.ui.close()
        QTimer.singleShot(0, lambda: QTest.keyClick(self.app.activeModalWidget(), Qt.Key.Key_Escape))
        self.assertIsNone(editor.edit_catalog(None, self.initial, self.output))
        self.assertFalse(self.output.exists())
        QTimer.singleShot(0, lambda: self.app.activeModalWidget().save.click())
        result = editor.edit_catalog(None, self.initial, self.output)
        self.assertEqual(editor._read(result), self.doc["models"])
