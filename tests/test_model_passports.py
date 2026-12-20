"""Model equivalence checks are independent of the simulator or a device."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from operator_stub.model_passports import audit, measure
from simulation.gazebo.fleet_scene import build_world, read_catalog, scene_identity

EXAMPLE = Path(__file__).resolve().parents[1] / "docs/model-passports"


class PassportChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.passport = self.root / "паспорт.json"
        self.model = self.root / "модель.sdf"
        self.passport.write_bytes((EXAMPLE / "bench.json").read_bytes())
        self.model.write_bytes((EXAMPLE / "bench.sdf").read_bytes())

    def test_merged_links_keep_mass_center_and_frames(self):
        result = audit(self.model, self.passport)
        self.assertTrue(result["matches"])
        self.assertEqual(len(result["sdf_sha256"]), 64)
        self.assertAlmostEqual(result["actual"]["center_m"][0], .015)

    def test_missing_inertia_despite_intact_shapes(self):
        data = self.model.read_text().replace("<mass>1.2</mass>", "<mass>1</mass>")
        self.model.write_text(data)
        self.assertEqual(audit(self.model, self.passport)["mismatches"], ["mass_kg"])

    def test_center_and_required_fixed_joint(self):
        ref = json.loads(self.passport.read_bytes())
        ref.update(center_m=[0, 0, 0], fixed_joints=["mount"])
        self.passport.write_text(json.dumps(ref))
        self.assertCountEqual(audit(self.model, self.passport)["mismatches"], ["fixed_joints", "center_m"])

    def test_fixed_assembly_with_relative_pose(self):
        data = b"""<sdf><model name='training'><link name='a'><inertial><mass>2</mass></inertial></link>
        <joint type='fixed' name='j'><parent>a</parent><child>b</child>
        <pose relative_to='a'>3 0 0 0 0 0</pose></joint><link name='b'><pose relative_to='j'>0 0 0 0 0 0</pose>
        <inertial><mass>1</mass></inertial></link></model></sdf>"""
        self.assertEqual(measure(data)["center_m"], [1, 0, 0])
        for bad in (data.replace(b"relative_to='a'", b"relative_to='b'"),
                    data.replace(b"3 0 0 0 0 0", b"3 0 0 0.1 0 0"),
                    data.replace(b">1<", b">nan<"), data.replace(b"fixed", b"ball"),
                    data.replace(b"<mass>1</mass>", b""), b'<!DOCTYPE sdf><sdf/>'):
            with self.assertRaises(ValueError):
                measure(bad)

    def test_bounded_passport_and_invalid_data(self):
        for data in (b'{', b'{"a":1,"a":2}', b'[]', b'null', b'X' * 32769,
                     self.passport.read_bytes().replace(b"1.2", b"true")):
            self.passport.write_bytes(data)
            with self.assertRaises(ValueError):
                audit(self.model, self.passport)

    def test_model_and_world_identity(self):
        models = read_catalog()
        scene = scene_identity(models, build_world(models))
        self.assertEqual(len(scene["passports"]), 3)
        self.assertTrue(all(not p["calibrated"] and not p["gravity"] and p["mass_kg"] == 1
                            and p["sensor_hz"] == 20 for p in scene["passports"]))
        second = deepcopy(models)
        second[0]["scale"] = 1.17
        changed = scene_identity(second, build_world(second))
        for field in ("catalog_sha256", "world_sha256"):
            self.assertNotEqual(scene[field], changed[field])

    def test_real_qt_dialog_shows_pass_and_mismatch(self):
        from PySide6.QtWidgets import QApplication, QFileDialog
        from operator_stub.fleet_editor import ModelPassportDialog
        app = QApplication.instance() or QApplication([])
        dialog = ModelPassportDialog(None, read_catalog())
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(dialog.close)
        for marker in ("совпали", "Расхождения"):
            with patch.object(QFileDialog, "getOpenFileName", side_effect=[(str(self.passport), ""),
                                                                          (str(self.model), "")]):
                dialog.verify_button.click()
            app.processEvents()
            self.assertIn(marker, dialog.result_label.text())
            self.model.write_bytes(self.model.read_bytes().replace(b"<mass>1.2</mass>", b"<mass>1</mass>"))
