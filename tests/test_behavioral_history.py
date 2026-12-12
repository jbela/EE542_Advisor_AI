import unittest
import json

from backend.personality_generation import (
    build_behavioral_messages,
)

from backend.conversation_intent import (
    classify_contextual_intent,
)


class TestBehavioralHistory(unittest.TestCase):

    def setUp(self):
        self.history = [
            {
                "role": "user",
                "content": "I feel overwhelmed.",
            },
            {
                "role": "assistant",
                "content": "What has been the hardest part lately?",
            },
        ]

    def test_contextual_followup_messages(self):
        messages = build_behavioral_messages(
            "daniel-brooks",
            "Mostly the math.",
            history=self.history,
        )

        self.assertIsNotNone(messages)

        payload = json.loads(messages[1]["content"])

        self.assertEqual(
            payload["current_message"],
            "Mostly the math.",
        )

        self.assertEqual(
            payload["recent_conversation"][0]["content"],
            "I feel overwhelmed.",
        )

    def test_assistant_claims_excluded(self):
        messages = build_behavioral_messages(
            "jennie-park",
            "Mostly the math.",
            history=self.history,
        )

        payload = json.loads(messages[1]["content"])

        self.assertTrue(all(
            item["role"] == "user"
            for item in payload["recent_conversation"]
        ))

    def test_history_separated_from_system_prompt(self):
        messages = build_behavioral_messages(
            "arjun-patel",
            "Mostly the math.",
            history=self.history,
        )

        self.assertNotIn(
            "I feel overwhelmed.",
            messages[0]["content"],
        )

    def test_academic_followup_blocked(self):
        history = [
            {
                "role": "user",
                "content": "What are the prerequisites for EE 562?",
            },
            {
                "role": "assistant",
                "content": "EE 503 is required. [1]",
            },
        ]

        messages = build_behavioral_messages(
            "daniel-brooks",
            "Would that work for me?",
            history=history,
        )

        self.assertIsNone(messages)

    def test_ambiguous_decisions_blocked(self):
        for question in (
            "Is that allowed?",
            "Would that work for me?",
            "Can I do that?",
            "What about next semester?",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    classify_contextual_intent(
                        question,
                        self.history,
                    ),
                    "academic",
                )

    def test_explicit_academic_question_blocked(self):
        messages = build_behavioral_messages(
            "jennie-park",
            "Can I take EE 562?",
            history=self.history,
        )

        self.assertIsNone(messages)

    def test_forgotten_history_excluded(self):
        history = [
            {
                "role": "user",
                "content": "I'm interested in robotics.",
            },
            {
                "role": "assistant",
                "content": "Let's discuss robotics.",
            },
            {
                "role": "user",
                "content": "Forget my academic interests.",
            },
            {
                "role": "assistant",
                "content": "Your robotics interest is forgotten.",
            },
        ]

        messages = build_behavioral_messages(
            "daniel-brooks",
            "I feel overwhelmed.",
            history=history,
        )

        self.assertNotIn(
            "robotics",
            json.dumps(messages),
        )

    def test_memory_and_history_combined(self):
        messages = build_behavioral_messages(
            "arjun-patel",
            "Mostly the math.",
            memory={
                "academic_level": "graduate",
                "academic_interest": "robotics",
            },
            history=self.history,
        )

        payload = json.loads(messages[1]["content"])

        self.assertEqual(
            payload["student_context"]["academic_interest"],
            "robotics",
        )

        self.assertIn("recent_conversation", payload)

    def test_no_history_backward_compatibility(self):
        messages = build_behavioral_messages(
            "daniel-brooks",
            "I feel overwhelmed.",
        )

        self.assertEqual(
            messages[1]["content"],
            "I feel overwhelmed.",
        )


class TestContextualBehavioralService(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):
        self.history = [
            {
                "role": "user",
                "content": "I feel overwhelmed.",
            },
            {
                "role": "assistant",
                "content": "What has been hardest lately?",
            },
        ]

    async def test_contextual_generation(self):
        from unittest.mock import AsyncMock
        from backend.personality_service import (
            generate_behavioral_conversation,
        )

        chat = AsyncMock(side_effect=[
            "Y",
            "Which mathematical concepts are challenging?",
        ])

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "Mostly the math.",
            chat,
            history=self.history,
        )

        self.assertEqual(result["intent"], "conversation")
        self.assertEqual(chat.await_count, 2)

        classification = chat.call_args_list[0].args[0]
        generation = chat.call_args_list[1].args[0]

        self.assertIn(
            "Latest student message: Mostly the math.",
            classification[1]["content"],
        )

        self.assertIn(
            "What has been hardest lately?",
            classification[1]["content"],
        )

        payload = json.loads(generation[1]["content"])

        self.assertEqual(
            payload["current_message"],
            "Mostly the math.",
        )

        self.assertIn(
            "I feel overwhelmed.",
            json.dumps(payload),
        )

    async def test_contextual_academic_guard(self):
        from unittest.mock import AsyncMock
        from backend.personality_service import (
            generate_behavioral_conversation,
        )

        chat = AsyncMock()

        result = await generate_behavioral_conversation(
            "jennie-park",
            "Is that allowed?",
            chat,
            history=self.history,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_contextual_uncertainty(self):
        from unittest.mock import AsyncMock
        from backend.personality_service import (
            generate_behavioral_conversation,
        )

        chat = AsyncMock(return_value="N")

        result = await generate_behavioral_conversation(
            "arjun-patel",
            "Mostly the math.",
            chat,
            history=self.history,
        )

        self.assertEqual(result["intent"], "uncertain")
        self.assertEqual(result["answer"], "")
        chat.assert_awaited_once()

    async def test_contextual_nonconversation(self):
        from unittest.mock import AsyncMock
        from backend.personality_service import (
            generate_behavioral_conversation,
        )

        chat = AsyncMock(return_value="N")

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "Mostly the math.",
            chat,
            history=self.history,
        )

        self.assertEqual(result["intent"], "uncertain")
        self.assertEqual(result["answer"], "")
        chat.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
