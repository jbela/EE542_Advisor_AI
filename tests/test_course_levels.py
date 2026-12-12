import unittest

from rag.course_levels import (
    classify_course_level,
    requested_course_level,
)


class TestCourseLevels(unittest.TestCase):

    def setUp(self):
        self.config = {
            "course_level_ranges": {
                "undergraduate": {
                    "min": 100,
                    "max": 499,
                },
                "graduate": {
                    "min": 500,
                    "max": 799,
                },
            }
        }

    def test_undergraduate_course(self):
        self.assertEqual(
            classify_course_level("EE 460", self.config),
            "undergraduate",
        )

    def test_graduate_course(self):
        self.assertEqual(
            classify_course_level("EE 559", self.config),
            "graduate",
        )

    def test_course_suffix(self):
        self.assertEqual(
            classify_course_level("EE 577a", self.config),
            "graduate",
        )

    def test_boundary_values(self):
        cases = [
            ("EE 100", "undergraduate"),
            ("EE 499", "undergraduate"),
            ("EE 500", "graduate"),
            ("EE 799", "graduate"),
            ("EE 800", None),
        ]

        for code, expected in cases:
            with self.subTest(code=code):
                self.assertEqual(
                    classify_course_level(code, self.config),
                    expected,
                )

    def test_invalid_course_code(self):
        for code in [None, "", "invalid", "EE"]:
            self.assertIsNone(
                classify_course_level(code, self.config)
            )

    def test_missing_ranges(self):
        self.assertIsNone(
            classify_course_level("EE 559", {})
        )

    def test_overlapping_ranges(self):
        config = {
            "course_level_ranges": {
                "undergraduate": {"min": 100, "max": 600},
                "graduate": {"min": 500, "max": 799},
            }
        }

        self.assertIsNone(
            classify_course_level("EE 559", config)
        )

    def test_different_institution_numbering(self):
        config = {
            "course_level_ranges": {
                "undergraduate": {"min": 1000, "max": 4999},
                "graduate": {"min": 5000, "max": 9999},
            }
        }

        self.assertEqual(
            classify_course_level("CS 5100", config),
            "graduate",
        )

    def test_explicit_graduate_request(self):
        self.assertEqual(
            requested_course_level(
                "Which graduate EE courses teach machine learning?"
            ),
            "graduate",
        )

    def test_explicit_undergraduate_request(self):
        self.assertEqual(
            requested_course_level(
                "Which undergraduate courses teach networking?"
            ),
            "undergraduate",
        )

    def test_mixed_levels(self):
        questions = [
            "Compare graduate and undergraduate courses",
            "Compare undergraduate and graduate courses",
            "Compare graduate-level and undergraduate-level courses",
        ]

        for question in questions:
            self.assertIsNone(
                requested_course_level(question)
            )

    def test_unspecified_level(self):
        self.assertIsNone(
            requested_course_level(
                "Which courses teach machine learning?"
            )
        )

    def test_student_level_is_not_course_level(self):
        self.assertIsNone(
            requested_course_level(
                "I'm a master's student interested in machine learning."
            )
        )

    def test_degree_eligibility_is_not_course_level(self):
        self.assertIsNone(
            requested_course_level(
                "Can EE 460 count toward my master's degree?"
            )
        )


if __name__ == "__main__":
    unittest.main()
