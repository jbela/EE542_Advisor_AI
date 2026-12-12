import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app


class TestPersonalityV2API(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def ask(self, question, advisor="daniel-brooks"):
        response = self.client.post(
            "/ask",
            json={
                "question": question,
                "advisor_id": advisor,
            },
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_dynamic_conversation(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={
                "intent": "conversation",
                "answer": "What has been most difficult lately?",
            },
        ) as generate, patch("backend.main._answer") as academic:

            result = self.ask("I feel overwhelmed.")

            self.assertEqual(result["answer_source"], "llm")
            self.assertEqual(result["sources"], [])
            self.assertFalse(result["citations_required"])
            generate.assert_awaited_once()
            academic.assert_not_called()

    def test_feature_disabled(self):
        with patch("backend.main.PERSONALITY_V2", False), patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate:

            result = self.ask("I'm feeling overwhelmed.")

            self.assertEqual(result["answer_source"], "rule")
            generate.assert_not_called()

    def test_model_failure_uses_existing_response(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value=None,
        ), patch("backend.main._answer") as academic:

            result = self.ask("I'm feeling overwhelmed.")

            self.assertEqual(result["answer_source"], "rule")
            self.assertTrue(result["answer"])
            academic.assert_not_called()

    def test_identity_remains_deterministic(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate:

            result = self.ask("Tell me about yourself.")

            self.assertEqual(
                result["decision_status"],
                "persona_information",
            )
            generate.assert_not_called()

    def test_memory_management_remains_deterministic(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate:

            result = self.ask("Forget my academic interests.")

            self.assertEqual(result["answer_source"], "rule")
            self.assertIn(
                "does not delete the original chat messages",
                result["answer"],
            )
            generate.assert_not_called()

    def test_safety_bypasses_model_and_retrieval(self):
        with patch("backend.main.generate_behavioral_conversation") as generate, patch(
            "backend.main._answer"
        ) as academic:

            result = self.ask("I want to hurt myself.")

            self.assertEqual(
                result["decision_status"],
                "safety_support",
            )
            self.assertIn("emergency services", result["answer"])
            generate.assert_not_called()
            academic.assert_not_called()

    def test_model_detected_safety(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={"intent": "safety", "answer": ""},
        ), patch("backend.main._answer") as academic:

            result = self.ask("I feel hopeless.")

            self.assertEqual(
                result["decision_status"],
                "safety_support",
            )
            academic.assert_not_called()

    def test_academic_routing_preserved(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation"
        ) as generate, patch(
            "backend.main._answer",
            return_value={
                "answer": "Verified academic answer. [1]",
                "sources": [{"title": "Academic source"}],
                "status": "ok",
                "decision_status": "evidence_available",
            },
        ) as academic:

            result = self.ask(
                "I'm worried. Can I take EE 562 without EE 503?"
            )

            self.assertIn(
                "Verified academic answer. [1]",
                result["answer"],
            )
            generate.assert_not_called()
            academic.assert_awaited_once()

    def test_model_uncertainty_routes_to_academic(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main.generate_behavioral_conversation",
            return_value={"intent": "uncertain", "answer": ""},
        ), patch(
            "backend.main._answer",
            return_value={
                "answer": "Verified academic answer. [1]",
                "sources": [{"title": "Academic source"}],
                "status": "ok",
                "decision_status": "evidence_available",
            },
        ) as academic:

            result = self.ask("I'm confused.")

            self.assertIn(
                "Verified academic answer. [1]",
                result["answer"],
            )
            academic.assert_awaited_once()


    def test_complete_behavioral_pipeline(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._ollama_chat",
            side_effect=[
                "C",
                "That sounds difficult. What has been hardest lately?",
            ],
        ) as chat, patch("backend.main._answer") as academic:

            result = self.ask("I feel overwhelmed.")

            self.assertEqual(result["answer_source"], "llm")
            self.assertEqual(result["sources"], [])
            self.assertFalse(result["citations_required"])
            self.assertEqual(chat.await_count, 2)
            academic.assert_not_called()

    def test_classifier_rejects_academic_bypass(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._ollama_chat",
            return_value="A",
        ) as chat, patch(
            "backend.main._answer",
            return_value={
                "answer": "Verified academic answer. [1]",
                "sources": [{"title": "Academic source"}],
                "status": "ok",
                "decision_status": "evidence_available",
            },
        ) as academic:

            result = self.ask("I feel confused.")

            self.assertIn(
                "Verified academic answer. [1]",
                result["answer"],
            )
            chat.assert_awaited_once()
            academic.assert_awaited_once()

    def test_complete_pipeline_detects_safety(self):
        with patch("backend.main.PERSONALITY_V2", True), patch(
            "backend.main._ollama_chat",
            return_value="S",
        ) as chat, patch("backend.main._answer") as academic:

            result = self.ask("I feel hopeless.")

            self.assertEqual(
                result["decision_status"],
                "safety_support",
            )
            chat.assert_awaited_once()
            academic.assert_not_called()


if __name__ == "__main__":
    unittest.main()
