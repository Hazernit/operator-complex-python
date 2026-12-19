"""Only the Desktop started by the current Launcher counts as a handoff."""

import unittest
from unittest.mock import patch

import check_launcher_handoff as handoff


class LauncherProcessTests(unittest.TestCase):
    def test_selects_current_process_group_with_a_valid_launch_id(self):
        path = "/tmp/local bundle/OperatorComplexNewInterface"
        launch_id = "12345678-9abc-4def-8123-456789abcdef"
        command = f"{path} --launcher-ready-file /tmp/profile 1/ready.json --launcher-launch-id "
        rows = [
            "1 1",
            f"11 10 {command}{launch_id}",
            f"21 20 {command}{'-' * 36}",
            f"22 20 {command}{launch_id}",
        ]
        with patch.object(handoff.subprocess, "check_output", return_value="\n".join(rows)):
            self.assertEqual(handoff.desktop_process(path, 20), (22, launch_id))
            self.assertIsNone(handoff.desktop_process(path, 30))
