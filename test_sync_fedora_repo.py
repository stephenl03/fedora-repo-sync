import json
import subprocess
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import sync_fedora_repo as sync


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.run_command = self.enterContext(patch.object(sync.subprocess, "run"))
        self.request = self.enterContext(patch.object(sync, "urlopen"))
        self.feed("46 Beta", "44", "45")
        for tree in ("releases", "updates"):
            (self.root / tree / "42").mkdir(parents=True)

    def feed(self, *versions):
        entries = [
            {"variant": "Server", "arch": "x86_64", "version": version}
            for version in versions
        ]
        self.request.return_value = BytesIO(json.dumps(entries).encode())

    def test_sync_and_cleanup(self):
        sync.sync_repository(self.root)
        calls = self.run_command.call_args_list
        self.assertEqual(len(calls), 4)
        for index, release in enumerate((44, 43)):
            for offset, source in enumerate(
                (
                    f"releases/{release}/Everything/x86_64/os/",
                    f"updates/{release}/Everything/x86_64/",
                )
            ):
                call = calls[2 * index + offset]
                command = call.args[0]
                self.assertTrue(call.kwargs["check"])
                self.assertTrue(command[-2].endswith("/" + source))
                self.assertEqual(command[-1], self.root / source)
                self.assertTrue(command[-1].is_dir())
                self.assertIn("--exclude=debug", command)
                self.assertEqual("--exclude=drpms" in command, offset == 1)
        for tree in ("releases", "updates"):
            self.assertFalse((self.root / tree / "42").exists())

    def test_failed_transfer_preserves_old_mirror(self):
        self.run_command.side_effect = [None] * 3 + [
            subprocess.CalledProcessError(1, "rsync")
        ]
        with self.assertRaises(subprocess.CalledProcessError):
            sync.sync_repository(self.root)
        for tree in ("releases", "updates"):
            self.assertTrue((self.root / tree / "42").is_dir())

    def test_no_stable_release(self):
        self.feed("46 Beta")
        with self.assertRaises(ValueError):
            sync.sync_repository(self.root)
        self.run_command.assert_not_called()
