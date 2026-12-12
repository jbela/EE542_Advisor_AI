import unittest
from copy import deepcopy
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend.advisor_personas import PERSONAS


class TestContextualQueryAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

        self.history = [
            {
                "role": "user",
                "content": "I'm a master's student.",
            },
            {
                "role": "user",
                "content": "I'm interested in machine learning.",
            },
        ]

        self.result = {
            "answer": "Original academic answer. [1]",
            "sources": [{"title": "Example source"}],
            "status": "ok",
            "decision_status": "evidence_available",
        }

    def ask(self, advisor_id, question, history):
        with patch(
            "backend.main._answer",
            side_effect=lambda data: deepcopy(self.result),
        ) as academic:

            response = self.client.post(
                "/ask",
                json={
                    "question": question,
                    "advisor_id": advisor_id,
                    "conversation_history": history,
                },
            )

            self.assertEqual(response.status_code, 200)
            academic.assert_awaited_once()

            request = academic.call_args.args[0]
            result = response.json()

            self.assertEqual(request.conversation_history, [])
            self.assertEqual(result["sources"], self.result["sources"])
            self.assertIn(self.result["answer"], result["answer"])

            return request.question

    def test_all_advisors_use_memory(self):
        for advisor_id in PERSONAS:
            with self.subTest(advisor=advisor_id):
                self.assertEqual(
                    self.ask(
                        advisor_id,
                        "Which courses should I take?",
                        self.history,
                    ),
                    "Which graduate EE courses teach machine learning?",
                )

    def test_explicit_questions_preserved(self):
        questions = [
            "What are the prerequisites for EE 562?",
            "Which courses teach robotics?",
            "How can I maintain my F-1 status?",
            "What are my degree requirements?",
        ]

        for question in questions:
            self.assertEqual(
                self.ask("jennie-park", question, self.history),
                question,
            )

    def test_fast_mode_unchanged(self):
        question = "Which courses should I take?"

        self.assertEqual(
            self.ask(None, question, self.history),
            question,
        )

    def test_unknown_advisor_unchanged(self):
        question = "Which courses should I take?"

        self.assertEqual(
            self.ask("unknown", question, self.history),
            question,
        )

    def test_corrected_interest(self):
        history = self.history + [
            {
                "role": "user",
                "content": "Actually, I'm interested in robotics.",
            }
        ]

        self.assertEqual(
            self.ask(
                "jennie-park",
                "Which courses should I take?",
                history,
            ),
            "Which graduate EE courses teach robotics?",
        )

    def test_forgotten_interest(self):
        history = self.history + [
            {
                "role": "user",
                "content": "Forget my academic interests.",
            }
        ]

        question = "Which courses should I take?"

        self.assertEqual(
            self.ask("jennie-park", question, history),
            question,
        )

    def test_empty_history(self):
        question = "Which courses should I take?"

        self.assertEqual(
            self.ask("jennie-park", question, []),
            question,
        )

    def test_corrected_academic_level(self):
        history = self.history + [
            {
                "role": "user",
                "content": "Actually, I'm an undergraduate student.",
            }
        ]

        self.assertEqual(
            self.ask(
                "jennie-park",
                "Which courses should I take?",
                history,
            ),
            "Which undergraduate EE courses teach machine learning?",
        )


if __name__ == "__main__":
    unittest.main()
