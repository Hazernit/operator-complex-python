"""URL policy tests for the standalone WebEngine prototype."""
import importlib.util
import unittest

HAS_WEBENGINE = importlib.util.find_spec("PySide6.QtWebEngineCore") is not None

if HAS_WEBENGINE:
    from PySide6.QtCore import QUrl
    from frontend.desktop.recordings_webengine import PANEL_URL, local_path


@unittest.skipUnless(HAS_WEBENGINE, "Run this prototype test with matching PySide6-Addons")
class PanelUrlTests(unittest.TestCase):
    def test_only_local_entry_and_build_assets_are_allowed(self):
        for suffix, expected in (
            ("", "/index.html"),
            ("#recordings", "/index.html"),
        ):
            with self.subTest(suffix=suffix):
                self.assertEqual(local_path(QUrl(PANEL_URL + suffix)), expected)

        for name in ("panel-AQ12.js", "styles.css", "catalog.json"):
            url = QUrl(f"operator-recordings://panel/assets/{name}")
            self.assertEqual(local_path(url), f"/assets/{name}")

    def test_rejects_external_file_wrong_host_credential_and_unexpected_paths(self):
        for url in (
            "https://example.invalid/assets/catalog.json",
            "file:///C:/asset.json",
            "operator-recordings://remote/assets/catalog.json",
            "operator-recordings://user@panel/assets/a.json",
            "operator-recordings://panel:443/assets/a.json",
            "operator-recordings://panel/assets/a.json?extra=1",
            "operator-recordings://panel/assets/nested/a.json",
            "operator-recordings://panel/assets/%2e%2e/config.json",
            "operator-recordings://panel/assets/app.exe",
        ):
            with self.subTest(url=url):
                self.assertIsNone(local_path(QUrl(url)))
