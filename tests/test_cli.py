import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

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

    def test_incomplete_rpc_read_stops_the_worker_before_any_github_call(self):
        chain = object.__new__(steward.Chain)
        chain.realm = "gno.land/r/demo/issuesteward"
        github = Mock()
        for output in ("no data", "data: {", 'data: {"results":[]}',
                       'data: {"results":[{"V":{"@type":"/gno.StringValue","value":42}}]}'):
            with (self.subTest(output=output), patch.object(chain, "run", return_value=output),
                  self.assertRaisesRegex(steward.Stop, "unreadable realm result")):
                steward.execute(chain, github, "demo/issue-steward", 1)
        self.assertEqual(github.mock_calls, [])

    def test_malformed_proposal_stops_before_github_or_signing(self):
        chain = object.__new__(steward.Chain)
        github = Mock()
        fields = ["1", "demo/project", "123", "456", "2", "a" * 64, "documentation", "approved"]
        for index, invalid in ((1, "../project"), (2, ""), (3, "0"), (4, "-1"),
                               (5, "incomplete"), (7, "unknown")):
            malformed = fields.copy()
            malformed[index] = invalid
            with (self.subTest(field=index), patch.object(chain, "read_string", return_value="|".join(malformed)),
                  patch.object(chain, "call") as sign, self.assertRaisesRegex(steward.Stop, "invalid proposal")):
                steward.execute(chain, github, "demo/project", 1)
            sign.assert_not_called()
        self.assertEqual(github.mock_calls, [])

    def test_missing_config_identifies_setting(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(steward.Stop, "Set GNO_RPC"):
            steward.Chain()
