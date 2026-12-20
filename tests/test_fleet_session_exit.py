"""A stop request does not prove that the simulator closed cleanly."""

from types import SimpleNamespace
import unittest

from PySide6.QtCore import QProcess

from operator_stub.fleet_session import FleetSession


class FleetExitTests(unittest.TestCase):
    def test_exit_when_stop_was_already_requested(self):
        for status, code, ended, expect_error in (
            (QProcess.ExitStatus.NormalExit, 0, True, False),
            (QProcess.ExitStatus.NormalExit, 0, False, True),
            (QProcess.ExitStatus.NormalExit, 1, True, True),
            (QProcess.ExitStatus.CrashExit, 9, False, True),
        ):
            with self.subTest(status=status, code=code, ended=ended):
                completed = []
                session = SimpleNamespace(active=True, stopping=True, failure="",
                                          stream=SimpleNamespace(ended=ended), _diagnose=lambda: None,
                                          _receive=lambda: None, _complete=lambda: completed.append(True))
                FleetSession._exit(session, code, status)
                self.assertEqual([True], completed)
                self.assertEqual(expect_error, bool(session.failure))
