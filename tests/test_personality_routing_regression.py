import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend.advisor_personas import PERSONAS


class TestPersonalityRoutingRegression(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def ask(self, question, history=None, advisor="daniel-brooks"):
        response = self.client.post(
            "/ask",
            json={
                "question": question,
                "advisor_id": advisor,
                "conversation_history": history or [],
            },
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_student_profile_and_preferences_bypass_rag(self):
        questions = [
            "I'm a master's student.",
            "I'm a master's student interested in robotics.",
            "I'm interested in robotics.",
            "My career goal is to work on autonomous systems.",
            "Actually, I'm more interested in computer vision now.",
            "I prefer shorter answers from now on.",
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._answer"
        ) as academic, patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate:

            for advisor in PERSONAS:
                for question in questions:
                    with self.subTest(advisor=advisor, question=question):
                        result = self.ask(question, advisor=advisor)
                        self.assertEqual(result["sources"], [])
                        self.assertEqual(result["answer_source"], "rule")
                        self.assertFalse(result["citations_required"])

            academic.assert_not_called()
            generate.assert_not_called()

    def test_memory_recall_ignores_assistant_claims(self):
        history = [
            {
                "role": "user",
                "content": "I'm a master's student interested in robotics.",
            },
            {
                "role": "assistant",
                "content": "You completed EE 503 and interned at Amazon.",
            },
            {
                "role": "user",
                "content": "I prefer shorter answers from now on.",
            },
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._answer"
        ) as academic:

            result = self.ask(
                "What do you remember about me now?",
                history,
            )

            answer = result["answer"].lower()

            self.assertIn("graduate", answer)
            self.assertIn("robotics", answer)
            self.assertIn("concise", answer)
            self.assertNotIn("amazon", answer)
            self.assertNotIn("ee 503", answer)
            self.assertEqual(result["sources"], [])

            academic.assert_not_called()

    def test_memory_recall_after_forgetting(self):
        history = [
            {
                "role": "user",
                "content": "I'm a master's student interested in robotics.",
            },
            {
                "role": "user",
                "content": "I prefer shorter answers from now on.",
            },
            {
                "role": "user",
                "content": "Forget my academic interests.",
            },
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._answer"
        ) as academic:

            result = self.ask(
                "What do you remember about me now?",
                history,
            )

            answer = result["answer"].lower()

            self.assertNotIn("robotics", answer)
            self.assertIn("graduate", answer)
            self.assertIn("concise", answer)
            self.assertEqual(result["sources"], [])

            academic.assert_not_called()

    def test_longer_conversational_followup(self):
        history = [
            {
                "role": "user",
                "content": "I'm feeling overwhelmed with my studies.",
            },
            {
                "role": "assistant",
                "content": "What has been most difficult lately?",
            },
            {
                "role": "user",
                "content": "Mostly the math.",
            },
            {
                "role": "assistant",
                "content": "What have you tried so far?",
            },
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={
                "intent": "conversation",
                "answer": "Which approach has helped you most?",
            },
        ) as generate, patch(
            "backend.main._answer"
        ) as academic:

            result = self.ask(
                "I've already tried watching videos and practicing problems.",
                history,
            )

            self.assertEqual(result["answer_source"], "llm")
            self.assertEqual(result["sources"], [])
            generate.assert_awaited_once()
            academic.assert_not_called()

    def test_uncertain_personal_request_bypasses_rag(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={"intent": "academic", "answer": ""},
        ), patch("backend.main._answer") as academic:

            result = self.ask(
                "I'm struggling with math even though I study every day."
            )

            self.assertEqual(
                result["decision_status"],
                "student_context_required",
            )
            self.assertEqual(result["sources"], [])
            academic.assert_not_called()

    def test_memory_retained_beyond_old_history_limit(self):
        history = [
            {
                "role": "user",
                "content": "I'm interested in robotics.",
            },
            {
                "role": "user",
                "content": "I prefer shorter answers from now on.",
            },
        ]

        history += [
            {"role": "user", "content": f"Message {i}"}
            for i in range(40)
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._answer"
        ) as academic:

            result = self.ask(
                "What do you remember about me now?",
                history,
            )

            self.assertIn("robotics", result["answer"].lower())
            self.assertIn("concise", result["answer"].lower())
            academic.assert_not_called()


    def test_contextual_profile_acknowledgments(self):
        history = [
            {
                "role": "user",
                "content": "I'm feeling overwhelmed with my studies.",
            },
            {
                "role": "assistant",
                "content": "What has been most difficult lately?",
            },
            {
                "role": "user",
                "content": "Mostly the math.",
            },
            {
                "role": "assistant",
                "content": "What have you tried so far?",
            },
        ]

        questions = [
            "I'm a master's student interested in robotics.",
            "I prefer shorter answers from now on.",
        ]

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate, patch("backend.main._answer") as academic:

            for advisor in PERSONAS:
                for question in questions:
                    with self.subTest(advisor=advisor, question=question):
                        result = self.ask(question, history, advisor)

                        self.assertEqual(
                            result["decision_status"],
                            "conversation_acknowledgment",
                        )
                        self.assertEqual(result["answer_source"], "rule")
                        self.assertEqual(result["sources"], [])
                        self.assertFalse(result["citations_required"])

            generate.assert_not_called()
            academic.assert_not_called()


    def test_routing_independent_of_advisor_wording(self):
        responses = {
            "daniel-brooks": (
                "What subjects are you finding especially challenging?"
            ),
            "jennie-park": (
                "Let's organize your study schedule. How about "
                "we review your notes and prepare for upcoming classes?"
            ),
            "arjun-patel": (
                "Let's prioritize your classes and identify which "
                "assignments need your attention first."
            ),
        }

        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={
                "intent": "conversation",
                "answer": "Which mathematical concepts are difficult?",
            },
        ) as generate, patch("backend.main._answer") as academic:

            for advisor, answer in responses.items():
                with self.subTest(advisor=advisor):
                    history = [
                        {
                            "role": "user",
                            "content": "I'm feeling overwhelmed with my studies.",
                        },
                        {
                            "role": "assistant",
                            "content": answer,
                        },
                    ]

                    result = self.ask(
                        "Mostly the math.",
                        history,
                        advisor,
                    )

                    self.assertEqual(result["answer_source"], "llm")
                    self.assertEqual(result["sources"], [])
                    self.assertFalse(result["citations_required"])

            self.assertEqual(generate.await_count, 3)
            academic.assert_not_called()


if __name__ == "__main__":
    unittest.main()
