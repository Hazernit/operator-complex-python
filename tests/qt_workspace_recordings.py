import json
import os
from pathlib import Path
import tempfile
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QFileDialog

from frontend.desktop.recordings_panel import prepare_webengine, recordings_dist
from operator_stub.ui import OperatorWindow
from tests.qt_wait import wait_until


@unittest.skipUnless(
    find_spec('PySide6.QtWebEngineCore') and (recordings_dist() / 'index.html').is_file(),
    'Requires Qt WebEngine and the production React build.',
)
class WorkspaceRecordingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        prepare_webengine()
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = OperatorWindow()
        self.window.show()
        self.panel = self.window.recordings_page

    def tearDown(self):
        self.window.close()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def js(self, script):
        result = []
        self.panel._view.page().runJavaScript(script, result.append)
        self.assertTrue(wait_until(lambda: bool(result), timeout=5))
        return result[0]

    def show(self, section):
        self.window._select_subpanel(section)
        self.assertTrue(wait_until(lambda: self.panel._loaded, timeout=15), self.panel._status.text())
        self.assertTrue(wait_until(
            lambda: self.js(f"location.hash === '#desktop/{section}'"),
            timeout=5,
        ))

    def test_missing_react_bundle_offers_retry_and_recovers_after_repair(self):
        # A successful index.html load does not imply the module script executed.
        with tempfile.TemporaryDirectory() as directory:
            incomplete = Path(directory)
            (incomplete / 'index.html').write_bytes((recordings_dist() / 'index.html').read_bytes())
            with patch('frontend.desktop.recordings_panel.recordings_dist', return_value=incomplete):
                self.window._select_subpanel('reports')
                self.assertTrue(wait_until(lambda: self.panel._retry.isVisible(), timeout=20),
                                self.panel._status.text())
                self.assertFalse(self.panel._loaded)
                self.assertTrue(self.panel._status.isVisible())
            self.panel._retry.click()
            self.assertTrue(wait_until(lambda: self.panel._loaded, timeout=15))
            self.assertTrue(wait_until(
                lambda: self.js("Boolean(document.querySelector('.workspace-panel .report select option'))"),
                timeout=5,
            ))
            self.assertFalse(self.panel._retry.isVisible())

    def test_existing_react_panels_share_one_view_and_preserve_section_state(self):
        self.show('recordings')
        self.assertTrue(wait_until(lambda: self.js("Boolean(document.querySelector('table'))"), timeout=5))
        view = self.panel._view
        self.assertTrue(self.js("document.querySelector('.workspace-panel .sidebar') === null"))
        self.assertTrue(self.js("""
            const filter = [...document.querySelectorAll('.records .filters button')].find(
                node => node.textContent.includes('LiDAR'));
            if (filter) filter.click();
            Boolean(filter);
        """))
        active_filter = "document.querySelector('.records .filters [aria-pressed=true]')?.textContent"
        self.assertTrue(wait_until(lambda: self.js(f"{active_filter} === 'LiDAR'"), timeout=5))
        self.show('reports')
        self.assertTrue(wait_until(lambda: self.js("Boolean(document.querySelector('.report select'))"), timeout=5))
        selected = self.js("""
            const list = document.querySelector('.report select');
            list.selectedIndex = 1;
            list.dispatchEvent(new Event('change', {bubbles:true}));
            list.value;
        """)
        self.assertTrue(selected)
        self.window._set_section('simulation')
        self.show('recordings')
        self.assertIs(self.panel._view, view)
        self.assertEqual(self.js(active_filter), 'LiDAR')
        self.show('reports')
        self.assertEqual(self.js("document.querySelector('.report select').value"), selected)

    def test_embedded_report_saves_selected_json_to_the_path_chosen_by_the_user(self):
        self.show('reports')
        self.assertTrue(wait_until(lambda: self.js("Boolean(document.querySelector('.export-button'))"), timeout=5))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'chosen.json'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), 'JSON (*.json)')) as save:
                self.js("document.querySelector('.export-button').click()")
                self.assertTrue(wait_until(lambda: target.is_file() and target.stat().st_size > 0, timeout=10))
                save.assert_called_once()
            report = json.loads(target.read_text(encoding='utf-8'))
        self.assertEqual(report['schemaVersion'], 1)
        self.assertEqual(report['source'], 'training-fixtures')
        self.assertEqual(report['recording']['id'], self.js("document.querySelector('.report select').value"))
