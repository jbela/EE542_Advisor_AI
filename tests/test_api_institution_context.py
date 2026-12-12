import unittest

from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.main import app


class TestAPIInstitutionContext(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_usc_retrieval_propagation(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="usc",
            ),
            patch(
                "backend.main.get_context",
                return_value=[],
            ) as retrieval,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": "What are the prerequisites for EE 562?",
                    "term_code": "20271",
                },
            )

        self.assertEqual(response.status_code, 200)
        retrieval.assert_called_once()
        self.assertEqual(
            retrieval.call_args.kwargs["institution_id"],
            "usc",
        )

    def test_other_institution_retrieval_propagation(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="other",
            ),
            patch(
                "backend.main.get_context",
                return_value=[],
            ) as retrieval,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": "What are the prerequisites for EE 562?",
                    "term_code": "20271",
                },
            )

        self.assertEqual(response.status_code, 200)
        retrieval.assert_called_once()
        self.assertEqual(
            retrieval.call_args.kwargs["institution_id"],
            "other",
        )

    def test_grading_comparison_propagation(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="other",
            ),
            patch(
                "backend.main.compare_grading_profiles",
                return_value=None,
            ) as comparison,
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

        self.assertEqual(response.status_code, 200)

        comparison.assert_called_once_with(
            ["EE 510", "EE 542"],
            "20263",
            institution_id="other",
        )

    def test_usc_immigration_handler_not_used_elsewhere(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="other",
            ),
            patch(
                "backend.main.get_context",
                return_value=[],
            ),
            patch(
                "backend.main.final_semester_answer",
            ) as immigration,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": (
                        "Can I take fewer classes "
                        "in my final semester on an F-1 visa?"
                    ),
                },
            )

        self.assertEqual(response.status_code, 200)
        immigration.assert_not_called()

    def test_other_institution_email_demo_blocked(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="other",
            ),
            patch.dict(
                "os.environ",
                {"ALLOW_ADVISOR_EMAIL_DEMO": "1"},
            ),
            patch(
                "backend.main.get_demo_advising_response",
            ) as demo,
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": "What are my advisor updates?",
                    "include_demo_updates": True,
                },
            )

        self.assertEqual(response.status_code, 403)
        demo.assert_not_called()

    def test_usc_email_demo_disabled_by_default(self):
        with (
            patch(
                "backend.main.get_active_institution_id",
                return_value="usc",
            ),
            patch.dict(
                "os.environ",
                {"ALLOW_ADVISOR_EMAIL_DEMO": "0"},
            ),
        ):
            response = self.client.post(
                "/ask",
                json={
                    "question": "What are my advisor updates?",
                    "include_demo_updates": True,
                },
            )

        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
