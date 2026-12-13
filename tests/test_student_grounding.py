import unittest

from backend.student_grounding import unsupported_completion_claims


class TestStudentGrounding(unittest.TestCase):

    def test_fabricated_coursework(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed EE 503 and EE 510.",
                "I've already tried watching videos.",
            ),
            {"EE 503", "EE 510"},
        )

    def test_reported_coursework(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed EE 503 and EE 441.",
                "I've completed EE 503 and EE 441. Can I take EE 562?",
            ),
            set(),
        )

    def test_partial_fabrication(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed EE 503 and EE 510.",
                "I've completed EE 503.",
            ),
            {"EE 510"},
        )

    def test_conditional_statement(self):
        self.assertEqual(
            unsupported_completion_claims(
                "If you have completed EE 503, you may meet the requirement.",
                "What are the prerequisites?",
            ),
            set(),
        )

    def test_ordinary_prerequisite_information(self):
        self.assertEqual(
            unsupported_completion_claims(
                "EE 503 and EE 510 are listed prerequisites.",
                "What are the prerequisites?",
            ),
            set(),
        )

    def test_concurrent_course_not_completed(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed EE 503.",
                "I'm currently taking EE 503.",
            ),
            {"EE 503"},
        )

    def test_incomplete_course(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed EE 510.",
                "I've completed EE 503 but not EE 510.",
            ),
            {"EE 510"},
        )

    def test_course_recommendation(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You should consider taking EE 541.",
                "Which courses teach computer vision?",
            ),
            set(),
        )

    def test_other_department(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You have completed CSCI 570.",
                "I'm worried about programming.",
            ),
            {"CSCI 570"},
        )

    def test_oxford_comma(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You completed EE 503, EE 510, and EE 541.",
                "I'm interested in robotics.",
            ),
            {"EE 503", "EE 510", "EE 541"},
        )

    def test_curly_apostrophe(self):
        self.assertEqual(
            unsupported_completion_claims(
                "You\u2019ve completed EE 503.",
                "I'm interested in robotics.",
            ),
            {"EE 503"},
        )

    def test_missing_answer(self):
        self.assertEqual(
            unsupported_completion_claims(None, "Hello"),
            set(),
        )


    def test_third_person_coursework_claim(self):
        self.assertEqual(
            unsupported_completion_claims(
                "The student has completed and demonstrated strong "
                "proficiency in courses such as EE 202, EE 301, "
                "and MATH 245.",
                "Mostly the math.",
            ),
            {"EE 202", "EE 301", "MATH 245"},
        )


if __name__ == "__main__":
    unittest.main()
