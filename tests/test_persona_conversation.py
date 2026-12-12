import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.advisor_personas import PERSONAS
from backend.persona_conversation import answer_conversation_message


class TestPersonaConversation(unittest.TestCase):

    def test_conversational_messages(self):
        questions = [
            "Hi!",
            "I'm a master's student.",
            "I'm an undergraduate student.",
            "I'm interested in machine learning.",
            "Actually, I'm interested in computer vision.",
            "I want to work in robotics.",
            "I prefer concise answers.",
            "I prefer detailed answers.",
            "Forget my academic interests.",
            "Clear my student memory.",
            "Thank you.",
        ]

        for advisor_id in PERSONAS:
            for question in questions:
                with self.subTest(advisor=advisor_id, question=question):
                    self.assertIsNotNone(
                        answer_conversation_message(advisor_id, question)
                    )

    def test_academic_questions_not_intercepted(self):
        questions = [
            "Which courses should I take?",
            "What are the prerequisites for EE 562?",
            "Can I take EE 562?",
            "I'm a master's student. Can I take EE 562?",
            "I'm interested in robotics. Which courses should I take?",
            "How can I maintain my F-1 status?",
            "What are my degree requirements?",
            "Tell me about yourself.",
        ]

        for advisor_id in PERSONAS:
            for question in questions:
                self.assertIsNone(
                    answer_conversation_message(advisor_id, question)
                )

    def test_distinct_acknowledgments(self):
        answers = {
            answer_conversation_message(
                advisor_id, "I prefer concise answers."
            )
            for advisor_id in PERSONAS
        }

        self.assertEqual(len(answers), 3)

    def test_unknown_advisor(self):
        for advisor_id in (None, "", "unknown"):
            self.assertIsNone(
                answer_conversation_message(
                    advisor_id, "I'm a master's student."
                )
            )

    def test_memory_clearing_disclosure(self):
        for advisor_id in PERSONAS:
            answer = answer_conversation_message(
                advisor_id, "Forget my academic interests."
            )

            self.assertIn(
                "does not delete the original chat messages",
                answer,
            )

    def test_api_bypasses_academic_pipeline(self):
        client = TestClient(app)

        questions = [
            "I'm a master's student.",
            "I'm interested in machine learning.",
            "Actually, I'm interested in computer vision.",
            "I prefer concise answers.",
            "Forget my academic interests.",
            "Thank you.",
        ]

        with patch("backend.main.PERSONALITY_V2", False), patch(
            "backend.main._answer"
        ) as academic:
            for advisor_id in PERSONAS:
                for question in questions:
                    response = client.post(
                        "/ask",
                        json={
                            "question": question,
                            "advisor_id": advisor_id,
                        },
                    )

                    self.assertEqual(response.status_code, 200)

                    result = response.json()

                    self.assertEqual(
                        result["decision_status"],
                        "conversation_acknowledgment",
                    )

                    self.assertEqual(result["sources"], [])
                    self.assertEqual(result["referrals"], [])
                    self.assertFalse(result["citations_required"])

            academic.assert_not_called()


if __name__ == "__main__":
    unittest.main()
