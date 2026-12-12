"""Advisor personas change tone only, and only for advisors that have one."""
import unittest
from unittest.mock import patch

from backend import main
from backend.advisor_personas import PERSONAS, frame_answer
from tests.test_unified_api import FakeClient

EVIDENCE = [{
    "institution_id": "usc",
    "id": "20263_EE 542", "title": "EE 542 - Example",
    "text": "NOTICE: Historical term 20263. Prerequisites: EE 450",
    "url": "https://example.edu", "category": "course",
    "retrieval_method": "exact", "term_code": "20263",
    "requested_term": "20271", "historical": True,
}]
DANIEL = PERSONAS["daniel-brooks"]


class TestAdvisorPersonas(unittest.IsolatedAsyncioTestCase):
    async def _ask(self, advisor_id, evidence):
        with patch.object(main, "PERSONALITY_V2", False), \
             patch.object(main, "get_context", return_value=evidence), \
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

    async def test_unknown_advisor_is_unchanged(self):
        plain, plain_request = await self._ask(None, EVIDENCE)
        other, other_request = await self._ask("unknown", EVIDENCE)

        self.assertEqual(other["answer"], plain["answer"])
        self.assertEqual(other["sources"], plain["sources"])
        self.assertEqual(other_request, plain_request)

    async def test_all_personas_preserve_academic_answer(self):
        plain, plain_request = await self._ask(None, EVIDENCE)

        for advisor_id, persona in PERSONAS.items():
            with self.subTest(advisor=advisor_id):
                result, request = await self._ask(
                    advisor_id, EVIDENCE
                )

                self.assertEqual(request, plain_request)
                self.assertEqual(result["sources"], plain["sources"])
                self.assertIn(plain["answer"], result["answer"])

                self.assertTrue(
                    result["answer"].startswith(
                        persona["found"]["openers"]
                    )
                )

                self.assertTrue(
                    result["answer"].endswith(
                        persona["found"]["closers"]
                    )
                )

    async def test_all_personas_handle_unverified_evidence(self):
        plain, _ = await self._ask(None, [])

        for advisor_id, persona in PERSONAS.items():
            with self.subTest(advisor=advisor_id):
                result, _ = await self._ask(advisor_id, [])

                self.assertIn(plain["answer"], result["answer"])

                self.assertTrue(
                    result["answer"].startswith(
                        persona["unverified"]["openers"]
                    )
                )

                self.assertEqual(result["sources"], plain["sources"])

    def test_personas_have_distinct_voices(self):
        result = {
            "answer": "The verified prerequisite is EE 503. [1]",
            "sources": [{}],
        }

        answers = [
            frame_answer(advisor_id, result, "What are the prerequisites?")
            for advisor_id in PERSONAS
        ]

        self.assertEqual(len(set(answers)), 3)

    def test_all_personas_are_stable(self):
        result = {
            "answer": "The verified prerequisite is EE 503. [1]",
            "sources": [{}],
        }

        for advisor_id in PERSONAS:
            with self.subTest(advisor=advisor_id):
                first = frame_answer(advisor_id, result, "Example question")
                second = frame_answer(advisor_id, result, "Example question")

                self.assertEqual(first, second)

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
