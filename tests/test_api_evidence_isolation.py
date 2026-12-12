import unittest

from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.main import app


class TestAPIEvidenceIsolation(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def check_rejected(self, docs):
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
            patch(
                "backend.main.classify_evidence",
            ) as classify,
            patch(
                "backend.main.final_semester_answer",
            ) as policy,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": "What are the prerequisites for EE 562?",
                    "term_code": "20271",
                },
            )

        self.assertEqual(
            response.status_code,
            503,
            response.text,
        )

        llm.assert_not_called()
        classify.assert_not_called()
        policy.assert_not_called()

        self.assertNotIn("sources", response.json())

    def test_foreign_evidence_rejected(self):
        self.check_rejected([{
            "institution_id": "other",
            "text": "Foreign academic policy.",
        }])

    def test_missing_institution_rejected(self):
        self.check_rejected([{
            "text": "Unscoped academic evidence.",
        }])

    def test_mixed_evidence_rejected(self):
        self.check_rejected([
            {"institution_id": "usc"},
            {"institution_id": "other"},
        ])

    def test_nested_catalog_rejected(self):
        self.check_rejected([{
            "institution_id": "usc",
            "catalog_record": {
                "institution_id": "other",
            },
        }])

    def test_foreign_verified_rule_rejected(self):
        self.check_rejected([{
            "institution_id": "usc",
            "prerequisite_verification": {
                "institution_id": "other",
                "status": "verified",
            },
        }])

    def test_foreign_grading_comparison_rejected(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="usc",
            ),
            patch(
                "backend.main.compare_grading_profiles",
                return_value={
                    "answer": "Foreign grading information.",
                    "sources": [{
                        "institution_id": "other",
                    }],
                },
            ),
            patch(
                "backend.main._ollama_chat",
            ) as llm,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": (
                        "Compare the grading policies of "
                        "EE 510 and EE 542 in Fall 2026."
                    ),
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(
            "Foreign grading information",
            response.text,
        )
        llm.assert_not_called()


    def test_foreign_immigration_evidence_rejected(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="usc",
            ),
            patch(
                "backend.main.get_context",
                return_value=[],
            ),
            patch(
                "backend.main.final_semester_answer",
                return_value={
                    "answer": "Foreign immigration policy.",
                    "sources": [{
                        "institution_id": "other",
                    }],
                },
            ) as policy,
            patch(
                "backend.main._ollama_chat",
            ) as llm,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": (
                        "Can I take only two classes "
                        "in my final semester on an F-1 visa?"
                    ),
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(
            "Foreign immigration policy",
            response.text,
        )
        policy.assert_called_once()
        llm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
