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
        self.run_command.return_value.returncode = 0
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
        sync.sync_repository(self.root, 2, set())
        calls = [
            c for c in self.run_command.call_args_list if "--list-only" not in c.args[0]
        ]
        self.assertEqual(len(calls), 6)
        for index, release in enumerate((45, 44, 43)):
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
            sync.sync_repository(self.root, 2, set())
        for tree in ("releases", "updates"):
            self.assertTrue((self.root / tree / "42").is_dir())

    def test_no_stable_release(self):
        self.feed("46 Beta")
        with self.assertRaises(ValueError):
            sync.sync_repository(self.root, 2, set())
        self.run_command.assert_not_called()

    def test_pins_and_archive(self):
        sync.sync_repository(self.root, 2, {34, 42, 44})
        for tree in ("releases", "updates"):
            self.assertEqual(
                {p.name for p in (self.root / tree).iterdir()},
                {"34", "42", "43", "44", "45"},
            )
        self.assertEqual(self.run_command.call_count, 13)
        self.assertIn(
            sync.ARCHIVE + "/updates/34/", self.run_command.call_args.args[0][-2]
        )

    def test_current_only(self):
        sync.sync_repository(self.root, 0, set())
        self.assertEqual(self.run_command.call_count, 2)
        self.assertTrue((self.root / "updates/45").is_dir())

    def test_negative_count(self):
        with self.assertRaises(ValueError):
            sync.sync_repository(self.root, -1, set())
        self.run_command.assert_not_called()
