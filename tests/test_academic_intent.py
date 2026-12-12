import unittest

from rag.academic_intent import (
    detect_academic_level,
    is_degree_policy,
)

from rag.advisor_retrieval import choose_retrieval_method


class TestAcademicIntent(unittest.TestCase):

    def test_graduation_credits(self):
        question = "How many credits do I need to graduate?"

        self.assertTrue(is_degree_policy(question))
        self.assertIsNone(detect_academic_level(question))

    def test_graduate_degree(self):
        self.assertEqual(
            detect_academic_level("Master's degree requirements"),
            "graduate",
        )

    def test_undergraduate_degree(self):
        self.assertEqual(
            detect_academic_level("Bachelor's degree requirements"),
            "undergraduate",
        )

    def test_undergraduate_courses_for_graduate_degree(self):
        question = (
            "Can undergraduate courses count toward "
            "my graduate degree?"
        )

        self.assertTrue(is_degree_policy(question))

        self.assertEqual(
            detect_academic_level(question),
            "graduate",
        )

    def test_mixed_academic_levels(self):
        questions = [
            "Compare graduate and undergraduate requirements",
            "Compare undergraduate and graduate requirements",
            "Compare graduate and undergraduate degree programs",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertIsNone(
                    detect_academic_level(question)
                )

    def test_degree_policy_routing(self):
        questions = [
            "How many units do I need to graduate?",
            "How many credits do I need to finish my degree?",
            "Can I count 400-level courses toward my master's degree?",
            "Can EE 460 count toward my master's degree?",
            "What are the graduate degree requirements?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    "policy",
                )

    def test_course_discovery_preserved(self):
        question = (
            "Which graduate EE courses teach machine learning?"
        )

        self.assertFalse(is_degree_policy(question))

        self.assertEqual(
            choose_retrieval_method(question),
            "course",
        )

    def test_exact_course_lookup_preserved(self):
        questions = [
            "How many units is EE 510?",
            "What are the prerequisites for EE 562?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    "exact",
                )

    def test_graduate_course_level(self):
        self.assertEqual(
            detect_academic_level(
                "Which graduate EE courses teach machine learning?"
            ),
            "graduate",
        )

    def test_unspecified_academic_level(self):
        self.assertIsNone(
            detect_academic_level(
                "Which courses teach machine learning?"
            )
        )


if __name__ == "__main__":
    unittest.main()
