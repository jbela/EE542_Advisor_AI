import unittest

from unittest.mock import AsyncMock

from backend.personality_service import (
    generate_behavioral_conversation,
)

from backend.personality_generation import (
    validate_behavioral_response,
    BEHAVIORAL_TOKEN_BUDGET,
)


class TestBehavioralService(unittest.IsolatedAsyncioTestCase):

    async def test_successful_conversation(self):
        chat = AsyncMock(side_effect=[
            "C",
            "That sounds difficult. What has been hardest lately?",
        ])

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertEqual(result["intent"], "conversation")
        self.assertTrue(result["answer"])
        self.assertEqual(chat.await_count, 2)

    async def test_academic_bypasses_generation(self):
        chat = AsyncMock()

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "What are the prerequisites for EE 562?",
            chat,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_mixed_question_bypasses_generation(self):
        chat = AsyncMock()

        result = await generate_behavioral_conversation(
            "jennie-park",
            "I'm worried. Can I drop a class?",
            chat,
        )

        self.assertIsNone(result)
        chat.assert_not_called()

    async def test_semantic_academic_intent(self):
        chat = AsyncMock(return_value="A")

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel confused.",
            chat,
        )

        self.assertEqual(result["intent"], "academic")
        self.assertEqual(result["answer"], "")
        chat.assert_awaited_once()

    async def test_semantic_uncertainty(self):
        chat = AsyncMock(return_value="U")

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel confused.",
            chat,
        )

        self.assertEqual(result["intent"], "uncertain")
        chat.assert_awaited_once()

    async def test_invalid_classifier_output(self):
        chat = AsyncMock(return_value="Invalid output")

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertEqual(result["intent"], "uncertain")
        chat.assert_awaited_once()

    async def test_explicit_safety(self):
        chat = AsyncMock()

        result = await generate_behavioral_conversation(
            "arjun-patel",
            "I want to hurt myself.",
            chat,
        )

        self.assertEqual(result["intent"], "safety")
        chat.assert_not_called()

    async def test_semantic_safety(self):
        chat = AsyncMock(return_value="S")

        result = await generate_behavioral_conversation(
            "jennie-park",
            "I feel hopeless.",
            chat,
        )

        self.assertEqual(result["intent"], "safety")
        chat.assert_awaited_once()

    async def test_generation_failure(self):
        chat = AsyncMock(side_effect=[
            "C",
            ConnectionError(),
        ])

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)

    async def test_empty_generation(self):
        chat = AsyncMock(side_effect=["C", ""])

        result = await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)

    async def test_student_preference(self):
        chat = AsyncMock(side_effect=[
            "C",
            "What is your main concern?",
        ])

        await generate_behavioral_conversation(
            "daniel-brooks",
            "I feel overwhelmed.",
            chat,
            memory={"response_preference": "concise"},
        )

        messages, budget = chat.call_args.args

        self.assertIn(
            "Keep the response concise",
            messages[0]["content"],
        )

        self.assertEqual(
            budget,
            BEHAVIORAL_TOKEN_BUDGET,
        )

    async def test_distinct_behavioral_prompts(self):
        prompts = set()

        for advisor in (
            "daniel-brooks",
            "jennie-park",
            "arjun-patel",
        ):
            chat = AsyncMock(side_effect=[
                "C",
                "What has been difficult lately?",
            ])

            await generate_behavioral_conversation(
                advisor,
                "I feel overwhelmed.",
                chat,
            )

            messages = chat.call_args.args[0]
            prompts.add(messages[0]["content"])

        self.assertEqual(len(prompts), 3)


    async def test_behavioral_timeout(self):
        import asyncio
        from unittest.mock import patch

        async def slow_chat(messages, budget):
            await asyncio.sleep(1)
            return "A response."

        chat = AsyncMock(side_effect=[
            "C",
        ])

        async def inference(messages, budget):
            if budget == BEHAVIORAL_TOKEN_BUDGET:
                return await slow_chat(messages, budget)
            return await chat(messages, budget)

        with patch(
            "backend.personality_service.CONVERSATION_TIMEOUT",
            0.01,
        ):
            result = await generate_behavioral_conversation(
                "daniel-brooks",
                "I feel overwhelmed.",
                inference,
            )

        self.assertIsNone(result)

    async def test_unknown_advisor(self):
        chat = AsyncMock(return_value="C")

        result = await generate_behavioral_conversation(
            "unknown-advisor",
            "I feel overwhelmed.",
            chat,
        )

        self.assertIsNone(result)
        self.assertEqual(chat.await_count, 1)


class TestBehavioralValidation(unittest.TestCase):

    def test_valid_response(self):
        self.assertEqual(
            validate_behavioral_response("What has been difficult?"),
            "What has been difficult?",
        )

    def test_invalid_responses(self):
        for answer in (
            None,
            "",
            {},
            "a" * 1801,
            '{"answer": "Hello"}',
            "You qualify. [1]",
            "Visit https://example.com",
            "You have guaranteed enrollment.",
            "Your request is officially approved.",
        ):
            with self.subTest(answer=answer):
                self.assertIsNone(
                    validate_behavioral_response(answer)
                )


if __name__ == "__main__":
    unittest.main()
