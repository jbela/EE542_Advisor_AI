import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.persona_identity import (
    detect_identity_intent,
    answer_identity_question,
)
from config.advisor_profiles import load_profiles


class TestPersonaIdentity(unittest.TestCase):

    def test_all_advisor_identities(self):
        for profile in load_profiles():
            advisor_id = profile["id"]

            scenarios = [
                ("What is your name?", profile["name"]),
                ("Where are you from?", profile["hometown"]),
                ("What are your pronouns?", profile["pronouns"]),
                ("What kind of advisor are you?", profile["title"]),
                ("Tell me about yourself.", profile["introduction"]),
                ("What is your advising style?", profile["advising_philosophy"]),
            ]

            for question, expected in scenarios:
                with self.subTest(advisor=advisor_id, question=question):
                    answer = answer_identity_question(
                        advisor_id, question
                    )

                    self.assertIn(expected, answer)
                    self.assertIn("fictional AI advisor", answer)

    def test_academic_questions_not_intercepted(self):
        questions = [
            "What are the prerequisites for EE 562?",
            "What are the graduate degree requirements?",
            "Can you help me plan my next semester?",
            "Tell me about yourself and the prerequisites for EE 562.",
            "What is the advising policy for graduate students?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertIsNone(
                    detect_identity_intent(question)
                )

    def test_unknown_advisor(self):
        for advisor_id in (None, "", "unknown"):
            self.assertIsNone(
                answer_identity_question(
                    advisor_id, "Who are you?"
                )
            )

    def test_identity_normalization(self):
        questions = [
            "WHO ARE YOU?",
            "  Who are you?  ",
            "Who   are   you?",
        ]

        for question in questions:
            self.assertEqual(
                detect_identity_intent(question),
                "introduction",
            )

    def test_identity_api_bypasses_academic_pipeline(self):
        client = TestClient(app)

        with patch("backend.main._answer") as academic:
            for profile in load_profiles():
                response = client.post(
                    "/ask",
                    json={
                        "question": "Who are you?",
                        "advisor_id": profile["id"],
                    },
                )

                self.assertEqual(response.status_code, 200)

                result = response.json()

                self.assertEqual(
                    result["decision_status"],
                    "persona_information",
                )

                self.assertEqual(result["sources"], [])
                self.assertEqual(result["referrals"], [])
                self.assertEqual(result["category"], "routine")
                self.assertFalse(result["citations_required"])
                self.assertFalse(result["missing_citations"])

                self.assertIn(
                    "fictional AI advisor",
                    result["answer"],
                )

            academic.assert_not_called()

    def test_academic_api_still_uses_pipeline(self):
        client = TestClient(app)

        academic_result = {
            "answer": "Original academic answer. [1]",
            "sources": [{"title": "Example source"}],
            "status": "ok",
            "decision_status": "evidence_available",
        }

        with patch(
            "backend.main._answer",
            return_value=academic_result,
        ) as academic:
            response = client.post(
                "/ask",
                json={
                    "question": "What are the prerequisites for EE 562?",
                    "advisor_id": "jennie-park",
                },
            )

            self.assertEqual(response.status_code, 200)
            academic.assert_awaited_once()

            result = response.json()

            self.assertIn(
                "Original academic answer. [1]",
                result["answer"],
            )

            self.assertEqual(
                result["decision_status"],
                "evidence_available",
            )


if __name__ == "__main__":
    unittest.main()
