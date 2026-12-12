"""Signed integration tests against an isolated Gno node and GitHub fixture."""
import contextlib
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import steward
from examples.local_demo import REPO, DemoSession


class SignedFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = contextlib.ExitStack()
        cls.addClassCleanup(stack.close)
        cls.session = DemoSession(stack)
        cls.chain = cls.session.chain
        cls.gh = cls.session.gh
        cls.server = cls.session.server
        cls.next_id = 0

    def setUp(self):
        self.session.reset_issue()

    def role(self, name):
        self.session.role(name)

    def propose(self):
        self.role("worker")
        steward.triage(self.chain, self.gh, 1, lambda issue: {"label":"documentation","reason":"Setup instructions are missing."})
        type(self).next_id += 1
        return self.next_id

    def decide(self, id, approve="true"):
        self.role("maintainer")
        self.chain.call("Decide", id, approve)
        self.role("worker")

    def execute(self, id):
        return steward.execute(self.chain, self.gh, REPO, id)

    def test_approval_adds_only_target_label_and_executes_once(self):
        id = self.propose()
        self.execute(id)
        self.assertEqual(self.server.writes, 0)
        with self.assertRaises(steward.Stop):
            self.chain.call("Decide", id, "true")
        self.decide(id)
        self.execute(id)
        self.execute(id)
        self.assertEqual(self.chain.proposal(id)["status"], "observed")
        self.assertEqual(self.server.issue["labels"], [{"name":"help wanted"},{"name":"documentation"}])
        self.assertEqual(self.server.writes, 1)

    def test_reject_and_duplicate_decision(self):
        id = self.propose()
        self.decide(id, "false")
        self.execute(id)
        self.assertEqual(self.server.writes, 0)
        self.role("maintainer")
        with self.assertRaises(steward.Stop):
            self.chain.call("Decide", id, "true")
        self.assertEqual(self.chain.proposal(id)["status"], "rejected")

    def test_changed_issue(self):
        id = self.propose()
        self.decide(id)
        self.server.issue["body"] = "Different request"
        self.execute(id)
        self.assertEqual((self.chain.proposal(id)["status"], self.server.writes), ("stale", 0))

    def test_worker_restart_after_github_write(self):
        id = self.propose()
        self.decide(id)
        self.gh.add(1, "documentation")
        self.execute(id)
        self.assertEqual((self.chain.proposal(id)["status"], self.server.writes), ("already_present", 1))

    def test_deleted_label(self):
        id = self.propose()
        self.decide(id)
        self.server.label_exists = False
        self.execute(id)
        self.assertEqual((self.chain.proposal(id)["status"], self.server.writes), ("stale", 0))

    def test_wrong_worker_stops_before_github_write(self):
        id = self.propose()
        self.decide(id)
        self.role("maintainer")
        with self.assertRaises(steward.Stop):
            self.execute(id)
        self.assertEqual(self.server.writes, 0)
        self.assertEqual(self.chain.proposal(id)["status"], "approved")

    def test_read_only_review_and_public_page(self):
        id = self.propose()
        with patch("sys.argv", ["steward.py", "review", str(id)]):
            view = steward.main()
        self.assertIn("Reason: Setup instructions are missing.", view)
        page = self.chain.read_string(f'Render("p/{id}")')
        self.assertIn("Awaiting the maintainer", page)
        self.assertIn("https://github.com/demo/issue-steward/issues/1", page)
        self.assertEqual(self.server.writes, 0)

    def test_github_denials_allow_retry(self):
        for code in (401, 403, 429, 503):
            with self.subTest(code=code):
                id = self.propose()
                self.decide(id)
                self.server.write_error = code
                with self.assertRaises(HTTPError) as raised:
                    self.execute(id)
                self.assertEqual(raised.exception.code, code)
                self.assertEqual(self.chain.proposal(id)["status"], "approved")
                self.assertEqual(self.server.writes, 0)
                self.server.write_error = None
                self.execute(id)
                self.assertEqual(self.chain.proposal(id)["status"], "observed")
                self.session.reset_issue()

    def test_issue_changes_during_signer_preflight(self):
        id = self.propose()
        self.decide(id)
        call = self.chain.call
        def edit_after_simulation(*args, **kwargs):
            result = call(*args, **kwargs)
            if kwargs.get("simulate"):
                self.server.issue["body"] = "The issue was edited while signing."
            return result
        with patch.object(self.chain, "call", side_effect=edit_after_simulation):
            self.execute(id)
        self.assertEqual(self.chain.proposal(id)["status"], "stale")
        self.assertEqual(self.server.writes, 0)

    def test_public_history_tracks_only_signed_transitions(self):
        id = self.propose()
        def history():
            return self.chain.read_string(f'Render("p/{id}")')
        initial = history()
        self.assertRegex(initial, r"Proposed at block [1-9][0-9]*")
        self.assertNotIn("Approved at block", initial)
        self.decide(id)
        approved = history()
        self.assertRegex(approved, r"Approved at block [1-9][0-9]*")
        self.assertNotIn("Worker receipt at block", approved)
        self.execute(id)
        final = history()
        self.assertRegex(final, r"Worker receipt at block [1-9][0-9]*")
        self.assertIn("Approved at block", final)
