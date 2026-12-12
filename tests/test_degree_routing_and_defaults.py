import unittest

from unittest.mock import patch
from rag.advisor_retrieval import choose_retrieval_method
from rag.academic_intent import detect_academic_level
from config.institution_context import get_default_term
from backend.rag_service import get_context


class TestDegreeRouting(unittest.TestCase):

    def test_degree_abbreviations(self):
        questions = [
            ("How many units do I need for an MS in Electrical and Computer Engineering?", "graduate"),
            ("What are the MSEE requirements?", "graduate"),
            ("What are the MSECE requirements?", "graduate"),
            ("What are the BS in Electrical Engineering requirements?", "undergraduate"),
            ("What are the BSEE requirements?", "undergraduate"),
        ]

        for question, level in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    "policy",
                )
                self.assertEqual(
                    detect_academic_level(question),
                    level,
                )

    def test_course_routes_preserved(self):
        questions = [
            ("Which graduate EE courses teach machine learning?", "course"),
            ("How many units is EE 510?", "exact"),
            ("What are the prerequisites for EE 562?", "exact"),
            ("Is EE 562 offered in Spring 2027?", "availability"),
        ]

        for question, expected in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    expected,
                )


class TestDynamicDefaults(unittest.TestCase):

    def test_institution_default(self):
        with patch(
            "config.institution_context.load_institution_config",
            return_value={
                "institution_id": "other",
                "default_term": "20281",
            },
        ):
            self.assertEqual(
                get_default_term("other"),
                "20281",
            )

    def test_backend_default(self):
        with (
            patch(
                "backend.rag_service.get_default_term",
                return_value="20281",
            ),
            patch(
                "backend.rag_service.retrieve_for_advisor",
                return_value=[],
            ) as router,
        ):
            get_context(
                "What courses are available?",
                institution_id="other",
            )

            self.assertEqual(
                router.call_args.kwargs["term_code"],
                "20281",
            )

    def test_explicit_term_override(self):
        with (
            patch(
                "backend.rag_service.get_default_term",
            ) as default,
            patch(
                "backend.rag_service.retrieve_for_advisor",
                return_value=[],
            ) as router,
        ):
            get_context(
                "What courses are available?",
                term_code="20263",
                institution_id="other",
            )

            self.assertEqual(
                router.call_args.kwargs["term_code"],
                "20263",
            )

            default.assert_not_called()


if __name__ == "__main__":
    unittest.main()
