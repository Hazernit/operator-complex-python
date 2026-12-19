import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from operator_stub.__main__ import main
from operator_stub.launcher_ready import publish_ready


class LauncherReadyTests(unittest.TestCase):
    def test_atomically_publishes_utf8_ready_for_the_current_attempt(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            ready = directory / "ready.json"
            launch_id = uuid4()

            def replace(source, target):
                self.assertEqual(source.parent, directory)
                self.assertEqual(target, ready)
                self.assertFalse(ready.exists())
                self.assertEqual(json.loads(source.read_text(encoding="utf-8")), {
                    "schema_version": 1, "event": "ready", "launch_id": str(launch_id),
                })
                source.rename(target)

            with patch("operator_stub.launcher_ready.os.replace", side_effect=replace) as replace_call:
                publish_ready(ready, launch_id)
            replace_call.assert_called_once()
            self.assertEqual(list(directory.iterdir()), [ready])

    def test_removes_partial_file_on_publish_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with patch("operator_stub.launcher_ready.os.replace", side_effect=OSError("test failure")):
                with self.assertRaises(OSError):
                    publish_ready(directory / "ready.json", uuid4())
            self.assertEqual(list(directory.iterdir()), [])

    def test_requires_both_flags_and_a_valid_absolute_target(self):
        launch_id = str(uuid4())
        for arguments in (
            ["--launcher-launch-id", launch_id],
            ["--launcher-ready-file", str(Path.cwd() / "ready.json")],
            ["--launcher-ready-file", "relative.json", "--launcher-launch-id", launch_id],
            ["--launcher-ready-file", str(Path.cwd() / "ready.json"), "--launcher-launch-id", "invalid"],
        ):
            with self.subTest(arguments=arguments), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    main(arguments)
                self.assertEqual(result.exception.code, 2)

    def test_no_ready_signal_from_noninteractive_modes(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            ready = directory / "ready.json"
            arguments = ["--launcher-ready-file", str(ready), "--launcher-launch-id", str(uuid4())]
            for flags in (["--smoke-test"], ["--dashboard-fixture"], ["--screenshot", str(directory / "image.png")]):
                with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as result:
                        main([*flags, *arguments])
                    self.assertEqual(result.exception.code, 2)
                self.assertFalse(ready.exists())

    def test_desktop_releases_profile_if_window_initialization_fails(self):
        import os
        from PySide6.QtCore import QStandardPaths

        with tempfile.TemporaryDirectory() as temporary, \
                patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}), \
                patch.object(QStandardPaths, "writableLocation", return_value=temporary), \
                patch("operator_stub.__main__._run_window", side_effect=[RuntimeError("test window"), 0]):
            with self.assertRaisesRegex(RuntimeError, "test window"):
                main([])
            self.assertFalse(Path(temporary, "desktop.lock").exists())
            self.assertEqual(main([]), 0)

    def test_unavailable_profile_never_signals_ready(self):
        import os
        from PySide6.QtCore import QStandardPaths

        with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stderr(io.StringIO()), \
                patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}), \
                patch("operator_stub.__main__._run_window") as run_window:
            ready = Path(temporary, "ready.json")
            occupied = Path(temporary, "profile")
            occupied.write_text("existing file", encoding="utf-8")
            args = ["--launcher-ready-file", str(ready), "--launcher-launch-id", str(uuid4())]
            for location in ("", str(occupied)):
                with self.subTest(location=location), \
                        patch.object(QStandardPaths, "writableLocation", return_value=location):
                    self.assertEqual(main(args), 1)
                    self.assertFalse(ready.exists())
                    run_window.assert_not_called()
            self.assertEqual(occupied.read_text(encoding="utf-8"), "existing file")

    def test_interactive_desktop_rejects_duplicate_and_releases_lock_on_exit(self):
        import os
        from PySide6.QtCore import QLockFile, QStandardPaths

        with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stderr(io.StringIO()), \
                patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}), \
                patch.object(QStandardPaths, "writableLocation", return_value=temporary), \
                patch("operator_stub.__main__._run_window", return_value=0) as run_window:
            ready = Path(temporary) / "ready.json"
            arguments = ["--launcher-ready-file", str(ready), "--launcher-launch-id", str(uuid4())]
            instance = QLockFile(str(Path(temporary) / "desktop.lock"))
            self.assertTrue(instance.tryLock(0))
            try:
                self.assertEqual(main(arguments), 4)
                self.assertFalse(ready.exists())
                run_window.assert_not_called()
            finally:
                instance.unlock()

            self.assertEqual(main(arguments), 0)
            run_window.assert_called_once()
            self.assertFalse(Path(temporary, "desktop.lock").exists())
