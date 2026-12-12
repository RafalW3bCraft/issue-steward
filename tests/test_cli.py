import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import steward


class CliSafety(unittest.TestCase):
    def test_rpc_addresses(self):
        for url in ("http://127.0.0.1:26657", "http://[::1]:26657", "https://rpc.example.org"):
            self.assertEqual(steward.checked_rpc(url), url)
        for url in ("http://public.example", "https://name:pw@example.org", "file:///tmp/rpc", "https://host/?token=1"):
            with self.subTest(url=url), self.assertRaises(steward.Stop):
                steward.checked_rpc(url)

    def test_passphrase_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pass"
            path.write_text("fixture\n")
            path.chmod(0o600)
            self.assertEqual(steward.read_passphrase(path), "fixture\n")
            link = path.with_suffix(".link")
            link.symlink_to(path)
            with self.assertRaises(OSError):
                steward.read_passphrase(link)
            path.chmod(0o644)
            with self.assertRaises(steward.Stop):
                steward.read_passphrase(path)

    def test_missing_config_identifies_setting(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(steward.Stop, "Set GNO_RPC"):
            steward.Chain()
