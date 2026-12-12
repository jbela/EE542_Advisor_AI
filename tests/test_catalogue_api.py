import unittest

from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.main import app


class TestCatalogueAPI(unittest.TestCase):

    def test_catalogue_safeguards(self):
        client = TestClient(app)

        docs = [{
            "institution_id": "usc",
            "document_type": "policy",
            "catalogue_year": None,
            "title": "General degree requirements",
            "text": "This program requires 28 units.",
            "url": "https://example.edu/degree",
        }]

        questions = [
            (
                "What are the degree requirements for the 2025-2026 catalogue?",
                "catalogue_evidence_unavailable",
            ),
            (
                "What are the degree requirements for the 2023-2024 catalogue?",
                "catalogue_evidence_unavailable",
            ),
            (
                "What are the degree requirements for the 2025 catalogue?",
                "catalogue_context_required",
            ),
            (
                "Compare degree requirements for the 2024-2025 catalogue and the 2025-2026 catalogue",
                "catalogue_context_required",
            ),
            (
                "What are the degree requirements for the 2025-2028 catalogue?",
                "catalogue_context_required",
            ),
        ]

        for question, expected in questions:
            with self.subTest(question=question):
                with (
                    patch(
                        "backend.main.get_active_institution_id",
                        return_value="usc",
                    ),
                    patch(
                        "backend.main.get_context",
                        return_value=docs,
                    ),
                    patch(
                        "backend.main._ollama_chat",
                    ) as llm,
                ):
                    response = client.post(
                        "/ask",
                        json={
                            "question": question,
                            "term_code": "20271",
                        },
                    )

                self.assertEqual(
                    response.status_code,
                    200,
                    response.text,
                )

                result = response.json()

                self.assertEqual(
                    result["decision_status"],
                    expected,
                )

                self.assertEqual(result["sources"], [])
                self.assertNotIn("28 units", result["answer"])

                llm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
