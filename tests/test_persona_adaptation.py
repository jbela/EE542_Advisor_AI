import unittest
from copy import deepcopy

from backend.advisor_personas import PERSONAS, frame_answer
from backend.student_memory import extract_student_memory
from backend.conversation_context import (
    prepare_conversation_context,
    MAX_MESSAGES,
    MAX_MESSAGE_CHARS,
)


class TestPersonaAdaptation(unittest.TestCase):

    def setUp(self):
        self.question = "What are the prerequisites for EE 562?"
        self.result = {
            "answer": "Original academic answer. [1]",
            "sources": [{"title": "Example source"}],
            "decision_status": "evidence_available",
        }

    def test_repetition_reduction(self):
        for advisor_id in PERSONAS:
            with self.subTest(advisor=advisor_id):
                first = frame_answer(
                    advisor_id, self.result, self.question
                )

                second = frame_answer(
                    advisor_id, self.result, self.question,
                    history=[
                        {"role": "assistant", "content": first}
                    ],
                )

                self.assertNotEqual(first, second)
                self.assertIn(self.result["answer"], second)

    def test_concise_preference(self):
        for advisor_id in PERSONAS:
            normal = frame_answer(
                advisor_id, self.result, self.question
            )

            concise = frame_answer(
                advisor_id, self.result, self.question,
                memory={"response_preference": "concise"},
            )

            self.assertLess(len(concise), len(normal))
            self.assertTrue(
                concise.endswith(self.result["answer"])
            )
            self.assertNotIn(r"\n", concise)
            self.assertIn("\n\n", concise)

    def test_original_result_preserved(self):
        original = deepcopy(self.result)

        for advisor_id in PERSONAS:
            frame_answer(
                advisor_id, self.result, self.question,
                memory={"response_preference": "concise"},
            )

        self.assertEqual(self.result, original)

    def test_memory_correction(self):
        history = [
            {
                "role": "user",
                "content": "I'm interested in machine learning.",
            }
        ]

        memory = extract_student_memory(
            history,
            "Actually, I'm interested in robotics.",
        )

        self.assertEqual(
            memory["academic_interest"], "robotics"
        )

    def test_negative_interest(self):
        history = [
            {
                "role": "user",
                "content": "I'm interested in machine learning.",
            }
        ]

        memory = extract_student_memory(
            history,
            "I'm no longer interested in machine learning.",
        )

        self.assertIsNone(memory["academic_interest"])

    def test_clear_memory(self):
        history = [
            {
                "role": "user",
                "content": "I'm a master's student.",
            },
            {
                "role": "user",
                "content": "I prefer concise answers.",
            },
        ]

        memory = extract_student_memory(
            history, "Clear my student memory."
        )

        self.assertTrue(
            all(value is None for value in memory.values())
        )

    def test_conversation_limits(self):
        messages = [
            {"role": "user", "content": "a" * 3000}
            for _ in range(MAX_MESSAGES + 8)
        ]

        context = prepare_conversation_context(messages)

        self.assertEqual(len(context), MAX_MESSAGES)

        for message in context:
            self.assertEqual(len(message["content"]), MAX_MESSAGE_CHARS)

    def test_conversation_metadata_excluded(self):
        context = prepare_conversation_context([
            {
                "role": "user",
                "content": "Example question",
                "reply_email": "example@example.com",
                "review_access_token": "synthetic-token",
            }
        ])

        self.assertEqual(
            set(context[0]), {"role", "content"}
        )


if __name__ == "__main__":
    unittest.main()
