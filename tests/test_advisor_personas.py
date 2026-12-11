"""Advisor personas change tone only, and only for advisors that have one."""
import unittest
from unittest.mock import patch

from backend import main
from backend.advisor_personas import PERSONAS, frame_answer
from tests.test_unified_api import FakeClient

EVIDENCE = [{
    "id": "20263_EE 542", "title": "EE 542 - Example",
    "text": "NOTICE: Historical term 20263. Prerequisites: EE 450",
    "url": "https://example.edu", "category": "course",
    "retrieval_method": "exact", "term_code": "20263",
    "requested_term": "20271", "historical": True,
}]
DANIEL = PERSONAS["daniel-brooks"]


class TestAdvisorPersonas(unittest.IsolatedAsyncioTestCase):
    async def _ask(self, advisor_id, evidence):
        with patch.object(main, "get_context", return_value=evidence), \
             patch.object(main.httpx, "AsyncClient", FakeClient):
            FakeClient.last_request = None
            answer = await main.ask(main.Question(
                question="Prerequisites for EE 542?", advisor_id=advisor_id,
            ))
        return answer, FakeClient.last_request

    async def test_daniel_wraps_llm_answer_without_changing_prompt(self):
        plain, plain_request = await self._ask(None, EVIDENCE)
        daniel, daniel_request = await self._ask("daniel-brooks", EVIDENCE)
        # Same LLM input, so the same facts; only the framing differs.
        self.assertEqual(plain_request, daniel_request)
        self.assertIn(plain["answer"], daniel["answer"])
        self.assertTrue(daniel["answer"].startswith(DANIEL["found"]["openers"]))
        self.assertEqual(plain["sources"], daniel["sources"])

    async def test_other_advisors_are_unchanged(self):
        plain, _ = await self._ask(None, EVIDENCE)
        for advisor_id in ("jennie-park", "arjun-patel", "unknown"):
            other, _ = await self._ask(advisor_id, EVIDENCE)
            self.assertEqual(other["answer"], plain["answer"])

    async def test_daniel_uses_unverified_voice_without_evidence(self):
        plain, _ = await self._ask(None, [])
        daniel, _ = await self._ask("daniel-brooks", [])
        self.assertIn(plain["answer"], daniel["answer"])
        self.assertTrue(daniel["answer"].startswith(DANIEL["unverified"]["openers"]))

    def test_framing_is_stable(self):
        result = {"answer": "EE 547 covers cloud platforms. [1]", "sources": [{}]}
        first = frame_answer("daniel-brooks", result, "Is EE 542 cloud?")
        self.assertEqual(first, frame_answer("daniel-brooks", result, "Is EE 542 cloud?"))
        self.assertEqual(frame_answer(None, result, "q"), result["answer"])


if __name__ == "__main__":
    unittest.main()
