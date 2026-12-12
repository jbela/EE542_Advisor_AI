import unittest

from rag.advisor_retrieval import choose_retrieval_method


class TestPersonalPrerequisiteRouting(unittest.TestCase):

    def test_personal_prerequisite_questions(self):
        questions = [
            "I've completed EE 503 and EE 441. Can I take EE 562?",
            "I've completed EE 503 and EE 541. Can I take EE 562?",
            "I've completed EE 450 and EE 503. Can I take EE 597?",
            "I passed EE 503 and EE 510. Am I eligible for EE 562?",
            "I took EE 450 and EE 503. Can I take EE 597?",
            "I completed EE 503. Can I take EE 562?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    "exact",
                )

    def test_availability_preserved(self):
        questions = [
            "Can I take EE 562 in Spring 2027?",
            "Is EE 562 offered in Spring 2027?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    choose_retrieval_method(question),
                    "availability",
                )

    def test_general_prerequisites_preserved(self):
        self.assertEqual(
            choose_retrieval_method(
                "What are the prerequisites for EE 562?"
            ),
            "exact",
        )

    def test_history_preserved(self):
        self.assertEqual(
            choose_retrieval_method(
                "When was EE 562 last offered?"
            ),
            "history",
        )

    def test_clearance_policy_preserved(self):
        self.assertEqual(
            choose_retrieval_method(
                "How do I get D-clearance for EE 597?"
            ),
            "policy",
        )

    def test_degree_policy_preserved(self):
        self.assertEqual(
            choose_retrieval_method(
                "Can EE 460 count toward my master's degree?"
            ),
            "policy",
        )

    def test_course_discovery_preserved(self):
        self.assertEqual(
            choose_retrieval_method(
                "Which graduate EE courses teach machine learning?"
            ),
            "course",
        )


if __name__ == "__main__":
    unittest.main()
