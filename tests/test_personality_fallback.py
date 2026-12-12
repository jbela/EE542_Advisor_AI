import unittest

from backend.personality_fallback import (
    safety_response,
    conversation_fallback,
    CLARIFICATION_RESPONSE,
)

from backend.persona_conversation import (
    answer_conversation_message,
)


class TestPersonalityFallback(unittest.TestCase):

    def test_existing_personalities_preserved(self):
        question = "I'm feeling overwhelmed."

        for advisor in (
            "daniel-brooks",
            "jennie-park",
            "arjun-patel",
        ):
            with self.subTest(advisor=advisor):
                expected = answer_conversation_message(
                    advisor, question
                )

                self.assertIsNotNone(expected)

                self.assertEqual(
                    conversation_fallback(advisor, question),
                    expected,
                )

    def test_distinct_fallback_personalities(self):
        answers = {
            conversation_fallback(
                advisor,
                "I'm feeling overwhelmed.",
            )
            for advisor in (
                "daniel-brooks",
                "jennie-park",
                "arjun-patel",
            )
        }

        self.assertEqual(len(answers), 3)

    def test_unrecognized_conversation(self):
        self.assertEqual(
            conversation_fallback(
                "daniel-brooks",
                "I feel like everyone understands except me.",
            ),
            CLARIFICATION_RESPONSE,
        )

    def test_safety_response_discloses_ai_role(self):
        self.assertIn(
            "AI advising assistant",
            safety_response(),
        )

    def test_safety_response_encourages_human_support(self):
        response = safety_response()

        self.assertIn("emergency services", response)
        self.assertIn("someone you trust", response)
        self.assertIn("crisis support", response)

    def test_safety_response_checks_immediate_safety(self):
        self.assertIn(
            "Are you safe right now?",
            safety_response(),
        )

    def test_safety_response_is_institution_agnostic(self):
        self.assertNotIn("USC", safety_response())


if __name__ == "__main__":
    unittest.main()
