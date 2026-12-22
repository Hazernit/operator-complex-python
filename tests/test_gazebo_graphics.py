import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from scripts import gazebo_graphics as g


class GraphicsTests(unittest.TestCase):
    def test_log(self):
        self.assertEqual(g.renderer("01:02:03 GL_RENDERER = Mesa D3D12\nGL_VERSION: 4.5"),
                         {"GL_RENDERER": "Mesa D3D12", "GL_VERSION": "4.5"})

    def test_qml(self):
        msg = 'module "QtQuick.Layouts" is not installed'
        self.assertEqual(g.diagnostics(msg + "\n" + msg), [msg])

    def test_crash(self):
        self.assertEqual(g.classify({"gui": {"before_stop": -11, "exit": -11}},
                                    {"GL_RENDERER": "Mesa"}, []), "gui_exited")

    def test_shutdown(self):
        self.assertEqual(g.classify({"gui": {"before_stop": None, "exit": -9}},
                                    {}, []), "shutdown_error")

    def test_missing_renderer(self):
        self.assertEqual(g.classify({}, {}, []), "renderer_unknown")

    def test_failed_plugin(self):
        self.assertEqual(g.classify({}, {"GL_RENDERER": "Mesa"}, ["error"]), "runtime_error")

    @patch.object(g.platform, "freedesktop_os_release", return_value={"PRETTY_NAME": "test"})
    @patch.object(g, "probe", return_value={"error": "missing"})
    def test_absent_gazebo(self, probe, release):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "run"
            g.run(path, True, 1)
            self.assertEqual(json.loads((path / "report.json").read_text())["status"],
                             "gazebo_unavailable")
            self.assertEqual(probe.call_args.args[1]["GALLIUM_DRIVER"], "llvmpipe")
            with self.assertRaises(FileExistsError):
                g.run(path, False, 1)
