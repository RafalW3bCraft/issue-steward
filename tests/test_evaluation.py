import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import steward


class EvaluationTests(unittest.TestCase):
    def test_grader_records_mistakes_and_keeps_answers_out_of_prompt(self):
        cases = json.loads((Path(__file__).resolve().parents[1] / "evals/issues.json").read_text())
        self.assertEqual(len(cases), 10)
        def classifier(issue):
            self.assertEqual(set(issue), {"title", "body"})
            return {"label": "abstain"}
        report = steward.evaluate(cases, classifier, "fixture")
        self.assertEqual(report["matched"], 3)
        self.assertEqual(report["total"], 10)
        self.assertEqual(report["cases"][0]["actual"], "abstain")

    def test_invalid_answers_cannot_propose(self):
        chain, github = Mock(), Mock()
        chain.read_string.return_value = "42"
        issue = {"id": 12, "title": "Help", "body": "", "state": "open"}
        for decision in ({}, [], {"label": "arbitrary"}, {"label": "documentation", "reason": "x\ny"}):
            with self.subTest(decision=decision), self.assertRaises(steward.Stop):
                github.get.side_effect = [{"id": 42}, issue]
                steward.triage(chain, github, 1, lambda _, result=decision: result)
        github.get.side_effect = [{"id": 42}, issue]
        self.assertIn("Abstained", steward.triage(chain, github, 1, lambda _: {"label": "abstain"}))
        chain.call.assert_not_called()

    def test_provider_response_handling(self):
        issue = {"title": "Help", "body": None}
        with patch.dict(os.environ, OPENAI_MODEL="fixture", OPENAI_API_KEY="fixture"), patch("steward.request") as req:
            req.return_value = {"choices": []}
            with self.assertRaisesRegex(steward.Stop, "usable label"):
                steward.suggest(issue)
            req.return_value = {"choices": [{"message": {"content": '{"label":"abstain"}'}}]}
            self.assertEqual(steward.suggest(issue)["label"], "abstain")

    def test_recovery_messages(self):
        for code, headers, phrase in [
            (429, {"Retry-After": "30"}, "after 30 seconds"),
            (403, {"X-RateLimit-Remaining": "0"}, "rate limit resets"),
            (403, {}, "permissions"), (401, {}, "credential"),
            (503, {}, "before retrying"), (404, {}, "selected resource"),
        ]:
            error = HTTPError("https://api.github.com/repos/example/test", code, "", headers, None)
            self.assertIn(phrase, steward.http_message(error))
