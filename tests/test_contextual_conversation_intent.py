import unittest

from backend.conversation_intent import (
    classify_contextual_intent,
    has_explicit_academic_signal,
)


class TestContextualConversationIntent(unittest.TestCase):

    def setUp(self):
        self.conversation = [
            {
                "role": "user",
                "content": "I feel overwhelmed.",
            },
            {
                "role": "assistant",
                "content": "What has been the hardest part lately?",
            },
        ]

        self.academic = [
            {
                "role": "user",
                "content": "What are the prerequisites for EE 562?",
            },
            {
                "role": "assistant",
                "content": "EE 503 is required. [1]",
            },
        ]

    def test_conversational_followup(self):
        for question in (
            "Mostly the math.",
            "I already tried that.",
            "That's what bothers me.",
            "Programming.",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    classify_contextual_intent(
                        question, self.conversation
                    ),
                    "contextual_candidate",
                )

    def test_academic_followup_not_conversation(self):
        for question in (
            "Would that work for me?",
            "What about next semester?",
            "Is that allowed?",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    classify_contextual_intent(
                        question, self.academic
                    ),
                    "academic",
                )

    def test_explicit_academic_question_overrides_context(self):
        self.assertEqual(
            classify_contextual_intent(
                "Can I take EE 562?",
                self.conversation,
            ),
            "academic",
        )

    def test_policy_question_overrides_context(self):
        self.assertEqual(
            classify_contextual_intent(
                "Would dropping a class affect my visa?",
                self.conversation,
            ),
            "academic",
        )

    def test_safety_overrides_context(self):
        self.assertEqual(
            classify_contextual_intent(
                "I want to hurt myself.",
                self.conversation,
            ),
            "safety",
        )

    def test_identity_overrides_context(self):
        self.assertEqual(
            classify_contextual_intent(
                "Tell me about yourself.",
                self.conversation,
            ),
            "identity",
        )

    def test_memory_overrides_context(self):
        self.assertEqual(
            classify_contextual_intent(
                "Forget my academic interests.",
                self.conversation,
            ),
            "memory",
        )

    def test_no_history(self):
        self.assertEqual(
            classify_contextual_intent(
                "Mostly the math.", []
            ),
            "academic",
        )

    def test_incomplete_history(self):
        self.assertEqual(
            classify_contextual_intent(
                "Mostly the math.",
                self.conversation[:1],
            ),
            "academic",
        )

    def test_standalone_conversation(self):
        self.assertEqual(
            classify_contextual_intent(
                "I feel overwhelmed.", []
            ),
            "conversation_candidate",
        )

    def test_cited_previous_answer_blocks_contextual_route(self):
        history = [
            {
                "role": "user",
                "content": "I feel confused.",
            },
            {
                "role": "assistant",
                "content": "This is permitted. [1]",
            },
        ]

        self.assertEqual(
            classify_contextual_intent(
                "Would that work for me?", history
            ),
            "academic",
        )

    def test_forgotten_context_not_used(self):
        history = self.conversation + [
            {
                "role": "user",
                "content": "Forget everything I told you.",
            },
            {
                "role": "assistant",
                "content": "I'll stop using that information.",
            },
        ]

        self.assertEqual(
            classify_contextual_intent(
                "Mostly the math.", history
            ),
            "academic",
        )

    def test_explicit_academic_signal(self):
        self.assertTrue(
            has_explicit_academic_signal(
                "What are the prerequisites?"
            )
        )

        self.assertFalse(
            has_explicit_academic_signal(
                "Mostly the math."
            )
        )


if __name__ == "__main__":
    unittest.main()
