import unittest
from unittest.mock import patch

from backend import main


class TestStudentGroundingAPI(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.evidence = [{
            "institution_id": "usc",
            "id": "20263_EE 542",
            "title": "EE 542 - Example",
            "text": "NOTICE: Historical term 20263. Prerequisites: EE 450",
            "url": "https://example.edu",
            "category": "course",
            "retrieval_method": "exact",
            "term_code": "20263",
            "requested_term": "20271",
            "historical": True,
        }]

    async def ask(self, generated_answer):
        with patch.object(
            main, "get_context", return_value=self.evidence
        ), patch.object(
            main, "LLM_TOOLS", False
        ), patch.object(
            main, "_ollama_chat", return_value=generated_answer
        ) as chat:

            result = await main.ask(
                main.Question(
                    question="Prerequisites for EE 542?",
                    term_code="20271",
                )
            )

            chat.assert_awaited()

        return result

    async def test_fabricated_coursework_rejected(self):
        result = await self.ask(
            "You have completed EE 503 and EE 510. [1]"
        )

        self.assertEqual(
            result["decision_status"],
            "student_context_required",
        )
        self.assertEqual(result["answer_source"], "rule")
        self.assertEqual(result["sources"], [])
        self.assertFalse(result["citations_required"])
        self.assertNotIn(
            "You have completed EE 503",
            result["answer"],
        )

    async def test_legitimate_prerequisite_preserved(self):
        result = await self.ask(
            "According to the historical record [1], "
            "the listed prerequisite is EE 450."
        )

        self.assertIn("EE 450", result["answer"])
        self.assertTrue(result["sources"])
        self.assertNotEqual(
            result["decision_status"],
            "student_context_required",
        )

    async def test_conditional_coursework_preserved(self):
        result = await self.ask(
            "If you have completed EE 450, you may meet "
            "the historical listed prerequisite. [1]"
        )

        self.assertIn("EE 450", result["answer"])
        self.assertNotEqual(
            result["decision_status"],
            "student_context_required",
        )


if __name__ == "__main__":
    unittest.main()
