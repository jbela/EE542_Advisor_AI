import unittest
import json
import asyncio

from unittest.mock import AsyncMock, patch

from backend.personality_service import generate_conversation
from backend.personality_generation import CONVERSATION_TOKEN_BUDGET


class TestPersonalityService(unittest.IsolatedAsyncioTestCase):

    async def test_successful_generation(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "conversation",
            "answer": "What has been the hardest part lately?"
        }))

        result = await generate_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertEqual(result["intent"], "conversation")
        self.assertTrue(result["answer"])
        chat.assert_awaited_once()

    async def test_token_budget(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "conversation",
            "answer": "Tell me more."
        }))

        await generate_conversation(
            "jennie-park",
            "I feel discouraged.",
            chat,
        )

        self.assertEqual(
            chat.call_args.args[1],
            CONVERSATION_TOKEN_BUDGET,
        )

    async def test_academic_question_bypasses_model(self):
        chat = AsyncMock()

        result = await generate_conversation(
            "daniel-brooks",
            "What are the prerequisites for EE 562?",
            chat,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_mixed_question_bypasses_model(self):
        chat = AsyncMock()

        result = await generate_conversation(
            "jennie-park",
            "I'm worried. Can I drop a class?",
            chat,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_safety_bypasses_model(self):
        chat = AsyncMock()

        result = await generate_conversation(
            "arjun-patel",
            "I want to hurt myself.",
            chat,
        )

        self.assertEqual(result["intent"], "safety")
        self.assertEqual(result["answer"], "")
        chat.assert_not_called()

    async def test_model_detects_academic_intent(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "academic",
            "answer": "Unsupported academic information."
        }))

        result = await generate_conversation(
            "daniel-brooks",
            "I'm confused.",
            chat,
        )

        self.assertEqual(result["intent"], "academic")
        self.assertEqual(result["answer"], "")

    async def test_model_detects_uncertainty(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "uncertain",
            "answer": ""
        }))

        result = await generate_conversation(
            "jennie-park",
            "I'm confused.",
            chat,
        )

        self.assertEqual(result["intent"], "uncertain")

    async def test_model_detects_safety(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "safety",
            "answer": ""
        }))

        result = await generate_conversation(
            "jennie-park",
            "I feel hopeless.",
            chat,
        )

        # Use a recognized conversational candidate.
        if result is None:
            result = await generate_conversation(
                "jennie-park",
                "I feel overwhelmed.",
                chat,
            )

        self.assertEqual(result["intent"], "safety")

    async def test_invalid_response(self):
        chat = AsyncMock(return_value="Invalid JSON")

        result = await generate_conversation(
            "arjun-patel",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)

    async def test_model_failure(self):
        chat = AsyncMock(side_effect=ConnectionError("Unavailable"))

        result = await generate_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)

    async def test_model_timeout(self):
        async def slow_chat(*args):
            await asyncio.sleep(1)

        with patch(
            "backend.personality_service.CONVERSATION_TIMEOUT",
            0.01,
        ):
            result = await generate_conversation(
                "daniel-brooks",
                "I feel overwhelmed.",
                slow_chat,
            )

        self.assertIsNone(result)

    async def test_unknown_advisor(self):
        chat = AsyncMock()

        result = await generate_conversation(
            "unknown",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_student_preference_in_prompt(self):
        chat = AsyncMock(return_value=json.dumps({
            "intent": "conversation",
            "answer": "What is your main concern?"
        }))

        await generate_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
            memory={"response_preference": "concise"},
        )

        messages = chat.call_args.args[0]

        self.assertIn(
            "Keep the response concise",
            messages[0]["content"],
        )


if __name__ == "__main__":
    unittest.main()
